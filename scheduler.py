from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


class ScheduledTaskStatus:
    PENDING = 'pending'
    RUNNING = 'running'
    COMPLETED = 'completed'
    FAILED = 'failed'
    SKIPPED = 'skipped'


class AutomationScheduler:
    _instance = None
    _scheduler = None
    _app = None
    _tasks = {}
    _task_history = []
    _max_history_size = 1000
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super().__new__(cls)
        return cls._instance
    
    @classmethod
    def init_app(cls, app):
        cls._app = app
        
        try:
            from flask_apscheduler import APScheduler
            cls._scheduler = APScheduler()
            cls._scheduler.init_app(app)
            
            cls._register_default_tasks()
            
            if app.config.get('SCHEDULER_ENABLED', True):
                cls._scheduler.start()
                logger.info("APScheduler started successfully")
        except Exception as e:
            logger.error(f"Failed to initialize scheduler: {e}")
    
    @classmethod
    def _register_default_tasks(cls):
        cls.add_task(
            id='crowd_alert_check',
            name='客流预警检查',
            func=cls._run_crowd_alert_task,
            trigger='interval',
            minutes=30,
            description='每30分钟检查各景点客流状态，超过阈值发送预警',
            enabled=True,
        )
        
        cls.add_task(
            id='performance_reminder_check',
            name='演出提醒检查',
            func=cls._run_performance_reminder_task,
            trigger='interval',
            minutes=15,
            description='每15分钟检查即将开始的演出，发送提醒',
            enabled=True,
        )
        
        cls.add_task(
            id='reservation_reminder_check',
            name='预约提醒检查',
            func=cls._run_reservation_reminder_task,
            trigger='interval',
            minutes=10,
            description='每10分钟检查即将出发的预约，发送提醒',
            enabled=True,
        )
        
        cls.add_task(
            id='weather_check',
            name='天气检查',
            func=cls._run_weather_check_task,
            trigger='cron',
            hour=8,
            minute=0,
            description='每天早上8点检查天气并发送提醒',
            enabled=True,
        )
        
        cls.add_task(
            id='weather_check_afternoon',
            name='下午天气检查',
            func=cls._run_weather_check_task,
            trigger='cron',
            hour=14,
            minute=0,
            description='每天下午2点检查天气并发送提醒',
            enabled=True,
        )
        
        cls.add_task(
            id='ticket_status_sync',
            name='门票状态同步',
            func=cls._run_ticket_status_sync_task,
            trigger='interval',
            hours=1,
            description='每小时同步检查过期门票，更新状态',
            enabled=True,
        )
        
        cls.add_task(
            id='auto_freeze_tickets',
            name='自动冻结门票额度',
            func=cls._run_auto_freeze_tickets_task,
            trigger='cron',
            day_of_week='mon',
            hour=9,
            minute=0,
            description='每周一早上9点自动为合作旅行社冻结下周门票额度',
            enabled=True,
        )
        
        cls.add_task(
            id='generate_statistics_report',
            name='生成统计报告',
            func=cls._run_statistics_report_task,
            trigger='cron',
            hour=0,
            minute=0,
            description='每天凌晨生成前一天的运营统计报告',
            enabled=True,
        )
    
    @classmethod
    def add_task(
        cls,
        id: str,
        name: str,
        func: callable,
        trigger: str,
        description: str = '',
        enabled: bool = True,
        **trigger_args
    ):
        cls._tasks[id] = {
            'id': id,
            'name': name,
            'func': func,
            'trigger': trigger,
            'trigger_args': trigger_args,
            'description': description,
            'enabled': enabled,
            'last_run': None,
            'last_status': None,
            'run_count': 0,
            'fail_count': 0,
        }
        
        if enabled and cls._scheduler:
            try:
                cls._scheduler.add_job(
                    id=id,
                    func=func,
                    trigger=trigger,
                    **trigger_args
                )
                logger.info(f"Task registered: {name} ({id})")
            except Exception as e:
                logger.warning(f"Task {id} already exists, updating instead")
    
    @classmethod
    def remove_task(cls, id: str):
        if id in cls._tasks:
            del cls._tasks[id]
        if cls._scheduler:
            try:
                cls._scheduler.remove_job(id)
            except Exception:
                pass
    
    @classmethod
    def toggle_task(cls, id: str, enabled: bool):
        if id not in cls._tasks:
            return False
        
        cls._tasks[id]['enabled'] = enabled
        
        if cls._scheduler:
            if enabled:
                cls._scheduler.resume_job(id)
            else:
                cls._scheduler.pause_job(id)
        
        return True
    
    @classmethod
    def run_task_now(cls, id: str) -> Dict[str, Any]:
        if id not in cls._tasks:
            return {'success': False, 'message': f'Task {id} not found'}
        
        task = cls._tasks[id]
        func = task['func']
        
        start_time = datetime.now()
        status = ScheduledTaskStatus.RUNNING
        result = None
        error = None
        
        try:
            logger.info(f"Running task: {task['name']}")
            if cls._app:
                with cls._app.app_context():
                    result = func()
            else:
                result = func()
            status = ScheduledTaskStatus.COMPLETED
            task['run_count'] += 1
            logger.info(f"Task completed: {task['name']}")
        except Exception as e:
            status = ScheduledTaskStatus.FAILED
            error = str(e)
            task['fail_count'] += 1
            logger.error(f"Task failed: {task['name']} - {e}")
        
        end_time = datetime.now()
        duration = (end_time - start_time).total_seconds() * 1000
        
        task['last_run'] = start_time
        task['last_status'] = status
        
        history_entry = {
            'task_id': id,
            'task_name': task['name'],
            'start_time': start_time.isoformat(),
            'end_time': end_time.isoformat(),
            'duration_ms': duration,
            'status': status,
            'result': result,
            'error': error,
        }
        
        cls._task_history.append(history_entry)
        if len(cls._task_history) > cls._max_history_size:
            cls._task_history = cls._task_history[-cls._max_history_size:]
        
        return {
            'success': status == ScheduledTaskStatus.COMPLETED,
            'task_id': id,
            'task_name': task['name'],
            'status': status,
            'duration_ms': duration,
            'result': result,
            'error': error,
        }
    
    @classmethod
    def get_all_tasks(cls) -> Dict[str, Any]:
        tasks_list = []
        for id, task in cls._tasks.items():
            tasks_list.append({
                'id': task['id'],
                'name': task['name'],
                'description': task['description'],
                'trigger': task['trigger'],
                'trigger_args': task['trigger_args'],
                'enabled': task['enabled'],
                'last_run': task['last_run'].isoformat() if task['last_run'] else None,
                'last_status': task['last_status'],
                'run_count': task['run_count'],
                'fail_count': task['fail_count'],
            })
        
        return {
            'scheduler_running': cls._scheduler is not None and cls._scheduler.running if cls._scheduler else False,
            'tasks': tasks_list,
            'total_tasks': len(cls._tasks),
        }
    
    @classmethod
    def get_task_history(cls, task_id: Optional[str] = None, limit: int = 100) -> list:
        if task_id is not None:
            history = [h for h in cls._task_history if h['task_id'] == task_id]
        else:
            history = cls._task_history.copy()
        
        return sorted(history, key=lambda x: x['start_time'], reverse=True)[:limit]
    
    @staticmethod
    def _run_crowd_alert_task() -> Dict[str, Any]:
        from notification_service import CrowdAlertService
        result = CrowdAlertService.send_crowd_alerts()
        return {
            'alerts_sent': result,
            'timestamp': datetime.now().isoformat(),
        }
    
    @staticmethod
    def _run_performance_reminder_task() -> Dict[str, Any]:
        from notification_service import PerformanceReminderService
        result = PerformanceReminderService.send_performance_reminders()
        return {
            'reminders_sent': result,
            'timestamp': datetime.now().isoformat(),
        }
    
    @staticmethod
    def _run_reservation_reminder_task() -> Dict[str, Any]:
        from notification_service import ReservationReminderService
        result = ReservationReminderService.send_reservation_reminders()
        return {
            'reminders_sent': result,
            'timestamp': datetime.now().isoformat(),
        }
    
    @staticmethod
    def _run_weather_check_task() -> Dict[str, Any]:
        from weather_service import WeatherService
        result = WeatherService.check_and_send_alerts()
        return {
            'alerts_sent': result.get('alerts_sent', 0),
            'weather_data': result.get('weather', None),
            'timestamp': datetime.now().isoformat(),
        }
    
    @staticmethod
    def _run_ticket_status_sync_task() -> Dict[str, Any]:
        from models import db, Ticket
        from datetime import datetime
        
        now = datetime.utcnow()
        expired_count = 0
        
        expired_tickets = Ticket.query.filter(
            Ticket.status == 'valid',
            Ticket.valid_to < now,
        ).all()
        
        for ticket in expired_tickets:
            ticket.status = 'expired'
            expired_count += 1
        
        db.session.commit()
        
        return {
            'expired_tickets': expired_count,
            'timestamp': datetime.now().isoformat(),
        }
    
    @staticmethod
    def _run_auto_freeze_tickets_task() -> Dict[str, Any]:
        from auto_freeze_service import AutoFreezeService
        result = AutoFreezeService.auto_freeze_for_next_week()
        return {
            'freezes_created': result.get('freezes_created', 0),
            'agencies_processed': result.get('agencies_processed', 0),
            'total_tickets_frozen': result.get('total_tickets_frozen', 0),
            'timestamp': datetime.now().isoformat(),
        }
    
    @staticmethod
    def _run_statistics_report_task() -> Dict[str, Any]:
        from tour_service import TourCheckinService
        from datetime import datetime, timedelta
        
        end_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        start_time = end_time - timedelta(days=1)
        
        stats = TourCheckinService.get_checkin_statistics(start_time, end_time)
        
        report = {
            'report_date': start_time.strftime('%Y-%m-%d'),
            'generated_at': datetime.now().isoformat(),
            'statistics': stats,
        }
        
        return report


automation_scheduler = AutomationScheduler()
