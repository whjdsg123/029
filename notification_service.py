import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Callable
from collections import defaultdict

from models import (
    db, Message, PendingTask, User, ScenicSpot, PerformanceSchedule, VehicleReservation, Ticket
)
from config import Config


class MessageService:
    @staticmethod
    def get_message_by_id(message_id: int) -> Optional[Message]:
        return Message.query.get(message_id)
    
    @staticmethod
    def get_user_messages(
        user_id: int,
        message_type: Optional[str] = None,
        is_read: Optional[bool] = None,
        limit: int = 50,
    ) -> List[Message]:
        query = Message.query.filter_by(recipient_id=user_id)
        if message_type:
            query = query.filter_by(message_type=message_type)
        if is_read is not None:
            query = query.filter_by(is_read=is_read)
        
        return query.order_by(Message.created_at.desc()).limit(limit).all()
    
    @staticmethod
    def get_unread_count(user_id: int, message_type: Optional[str] = None) -> int:
        query = Message.query.filter_by(recipient_id=user_id, is_read=False)
        if message_type:
            query = query.filter_by(message_type=message_type)
        return query.count()
    
    @staticmethod
    def create_message(
        recipient_id: int,
        title: str,
        content: Optional[str] = None,
        message_type: str = 'notification',
        sender_id: Optional[int] = None,
        push_type: str = 'site',
        related_object_type: Optional[str] = None,
        related_object_id: Optional[int] = None,
    ) -> Message:
        message = Message(
            message_type=message_type,
            title=title,
            content=content,
            sender_id=sender_id,
            recipient_id=recipient_id,
            recipient_type='user',
            is_read=False,
            push_type=push_type,
            push_status='pending',
            related_object_type=related_object_type,
            related_object_id=related_object_id,
        )
        db.session.add(message)
        db.session.commit()
        
        return message
    
    @staticmethod
    def mark_as_read(message_id: int) -> bool:
        message = Message.query.get(message_id)
        if not message:
            return False
        
        message.is_read = True
        message.read_time = datetime.utcnow()
        db.session.commit()
        
        return True
    
    @staticmethod
    def mark_all_as_read(user_id: int) -> int:
        messages = Message.query.filter_by(recipient_id=user_id, is_read=False).all()
        count = 0
        for msg in messages:
            msg.is_read = True
            msg.read_time = datetime.utcnow()
            count += 1
        db.session.commit()
        
        return count
    
    @staticmethod
    def broadcast_message(
        user_ids: List[int],
        title: str,
        content: Optional[str] = None,
        message_type: str = 'notification',
        sender_id: Optional[int] = None,
    ) -> List[Message]:
        messages = []
        for user_id in user_ids:
            message = Message(
                message_type=message_type,
                title=title,
                content=content,
                sender_id=sender_id,
                recipient_id=user_id,
                recipient_type='user',
                is_read=False,
                push_type='site',
                push_status='pending',
            )
            db.session.add(message)
            messages.append(message)
        
        db.session.commit()
        return messages


class EmailService:
    @staticmethod
    def send_email(
        to_email: str,
        subject: str,
        body: str,
        is_html: bool = False,
    ) -> bool:
        if not Config.MAIL_SERVER or not Config.MAIL_USERNAME:
            return False
        
        try:
            msg = MIMEMultipart()
            msg['From'] = Config.MAIL_DEFAULT_SENDER
            msg['To'] = to_email
            msg['Subject'] = subject
            
            if is_html:
                msg.attach(MIMEText(body, 'html'))
            else:
                msg.attach(MIMEText(body, 'plain'))
            
            server = smtplib.SMTP(Config.MAIL_SERVER, Config.MAIL_PORT)
            if Config.MAIL_USE_TLS:
                server.starttls()
            
            if Config.MAIL_USERNAME and Config.MAIL_PASSWORD:
                server.login(Config.MAIL_USERNAME, Config.MAIL_PASSWORD)
            
            server.send_message(msg)
            server.quit()
            
            return True
        except Exception as e:
            print(f'邮件发送失败: {str(e)}')
            return False
    
    @staticmethod
    def send_ticket_email(ticket, user_email: str) -> bool:
        subject = f'您的景区门票预订确认 - {ticket.ticket_no}'
        body = f'''
        <html>
            <body>
                <h2>景区门票预订确认</h2>
                <p>尊敬的游客：</p>
                <p>您的门票已预订成功，以下是门票信息：</p>
                <table border="1" cellpadding="10">
                    <tr><td>门票编号</td><td>{ticket.ticket_no}</td></tr>
                    <tr><td>游客姓名</td><td>{ticket.tourist_name}</td></tr>
                    <tr><td>门票价格</td><td>¥{ticket.actual_price}</td></tr>
                    <tr><td>有效期</td><td>{ticket.valid_from.strftime('%Y-%m-%d')} 至 {ticket.valid_to.strftime('%Y-%m-%d')}</td></tr>
                </table>
                <p>请在入园时出示此邮件或二维码。</p>
                <p>祝您游玩愉快！</p>
            </body>
        </html>
        '''
        
        return EmailService.send_email(user_email, subject, body, is_html=True)
    
    @staticmethod
    def send_reservation_email(reservation, user_email: str) -> bool:
        subject = f'您的观光车/游船预约确认 - {reservation.reservation_no}'
        body = f'''
        <html>
            <body>
                <h2>观光车/游船预约确认</h2>
                <p>尊敬的游客：</p>
                <p>您的预约已确认，以下是预约信息：</p>
                <table border="1" cellpadding="10">
                    <tr><td>预约编号</td><td>{reservation.reservation_no}</td></tr>
                    <tr><td>乘客人数</td><td>{reservation.passenger_count}人</td></tr>
                    <tr><td>预约价格</td><td>¥{reservation.actual_price}</td></tr>
                    <tr><td>预约时间</td><td>{reservation.scheduled_time.strftime('%Y-%m-%d %H:%M')}</td></tr>
                </table>
                <p>请在预约时间前10分钟到达乘车点，出示二维码登车。</p>
            </body>
        </html>
        '''
        
        return EmailService.send_email(user_email, subject, body, is_html=True)


class PendingTaskService:
    @staticmethod
    def get_task_by_id(task_id: int) -> Optional[PendingTask]:
        return PendingTask.query.get(task_id)
    
    @staticmethod
    def get_user_tasks(
        user_id: int,
        status: Optional[str] = None,
        limit: int = 50,
    ) -> List[PendingTask]:
        query = PendingTask.query.filter_by(assignee_id=user_id)
        if status:
            query = query.filter_by(status=status)
        
        return query.order_by(PendingTask.priority, PendingTask.due_time).limit(limit).all()
    
    @staticmethod
    def get_pending_tasks(task_type: Optional[str] = None) -> List[PendingTask]:
        query = PendingTask.query.filter_by(status='pending')
        if task_type:
            query = query.filter_by(task_type=task_type)
        
        return query.order_by(PendingTask.priority, PendingTask.due_time).all()
    
    @staticmethod
    def create_task(
        task_type: str,
        title: str,
        description: Optional[str] = None,
        priority: int = 3,
        assignee_id: Optional[int] = None,
        due_time: Optional[datetime] = None,
        related_object_type: Optional[str] = None,
        related_object_id: Optional[int] = None,
    ) -> PendingTask:
        task = PendingTask(
            task_type=task_type,
            title=title,
            description=description,
            priority=priority,
            assignee_id=assignee_id,
            status='pending',
            due_time=due_time,
            related_object_type=related_object_type,
            related_object_id=related_object_id,
        )
        db.session.add(task)
        db.session.commit()
        
        if assignee_id:
            MessageService.create_message(
                recipient_id=assignee_id,
                title=f'新待办任务: {title}',
                content=description,
                message_type='notification',
                related_object_type='pending_task',
                related_object_id=task.id,
            )
        
        return task
    
    @staticmethod
    def complete_task(task_id: int, comment: Optional[str] = None) -> bool:
        task = PendingTask.query.get(task_id)
        if not task:
            return False
        
        task.status = 'completed'
        task.completed_time = datetime.utcnow()
        
        db.session.commit()
        
        return True
    
    @staticmethod
    def reassign_task(task_id: int, new_assignee_id: int) -> bool:
        task = PendingTask.query.get(task_id)
        if not task:
            return False
        
        task.assignee_id = new_assignee_id
        db.session.commit()
        
        MessageService.create_message(
            recipient_id=new_assignee_id,
            title=f'待办任务已分配给您: {task.title}',
            content=task.description,
            message_type='notification',
            related_object_type='pending_task',
            related_object_id=task.id,
        )
        
        return True


class CrowdAlertService:
    @staticmethod
    def check_crowd_levels() -> List[Dict[str, Any]]:
        from tour_service import ScenicSpotService
        
        all_spots = ScenicSpotService.get_all_crowd_status()
        alerts = []
        
        for spot in all_spots:
            crowd_level = spot['crowd_level']
            
            if crowd_level == 'critical':
                alerts.append({
                    'spot_id': spot['spot_id'],
                    'spot_name': spot['spot_name'],
                    'alert_level': 'critical',
                    'message': f'景点 {spot["spot_name"]} 已达到最大承载量的90%以上，当前游客: {spot["current_visitors"]}',
                    'current_visitors': spot['current_visitors'],
                    'max_capacity': spot['max_capacity'],
                    'crowd_ratio': spot['crowd_ratio'],
                })
            elif crowd_level == 'high':
                alerts.append({
                    'spot_id': spot['spot_id'],
                    'spot_name': spot['spot_name'],
                    'alert_level': 'warning',
                    'message': f'景点 {spot["spot_name"]} 游客较多，当前游客: {spot["current_visitors"]}',
                    'current_visitors': spot['current_visitors'],
                    'max_capacity': spot['max_capacity'],
                    'crowd_ratio': spot['crowd_ratio'],
                })
        
        return alerts
    
    @staticmethod
    def send_crowd_alerts() -> int:
        alerts = CrowdAlertService.check_crowd_levels()
        
        if not alerts:
            return 0
        
        managers = User.query.filter(
            User.user_type.in_(['manager', 'admin']),
            User.status == 'active',
        ).all()
        
        for alert in alerts:
            for manager in managers:
                message_type = 'warning' if alert['alert_level'] == 'critical' else 'notification'
                
                MessageService.create_message(
                    recipient_id=manager.id,
                    title=f'客流预警: {alert["spot_name"]}',
                    content=alert['message'],
                    message_type=message_type,
                    related_object_type='scenic_spot',
                    related_object_id=alert['spot_id'],
                )
                
                if manager.email:
                    EmailService.send_email(
                        to_email=manager.email,
                        subject=f'【客流预警】{alert["spot_name"]}',
                        body=alert['message'],
                    )
        
        return len(alerts) * len(managers)


class PerformanceReminderService:
    @staticmethod
    def get_upcoming_performances(hours_ahead: int = 2) -> List[Dict[str, Any]]:
        now = datetime.utcnow()
        reminder_time = now + timedelta(hours=hours_ahead)
        
        performances = PerformanceSchedule.query.filter(
            PerformanceSchedule.start_time > now,
            PerformanceSchedule.start_time <= reminder_time,
            PerformanceSchedule.status == 'scheduled',
        ).all()
        
        results = []
        for perf in performances:
            performance = perf.performance
            results.append({
                'schedule_id': perf.id,
                'performance_id': performance.id,
                'performance_name': performance.name,
                'location': perf.location or performance.location,
                'start_time': perf.start_time.isoformat(),
                'current_audience': perf.current_audience,
                'max_audience': perf.max_audience or performance.max_audience,
                'hours_until_start': (perf.start_time - now).total_seconds() / 3600,
            })
        
        return results
    
    @staticmethod
    def send_performance_reminders() -> int:
        upcoming = PerformanceReminderService.get_upcoming_performances(hours_ahead=2)
        
        if not upcoming:
            return 0
        
        users = User.query.filter_by(status='active').all()
        messages_sent = 0
        
        for perf in upcoming:
            hours = int(perf['hours_until_start'])
            minutes = int((perf['hours_until_start'] - hours) * 60)
            
            time_str = f'{hours}小时{minutes}分钟后' if hours > 0 else f'{minutes}分钟后'
            
            message_content = f'''
演出提醒: {perf['performance_name']}
地点: {perf['location']}
开始时间: {perf['start_time']}
{time_str}开始，请提前入场。
            '''.strip()
            
            for user in users:
                MessageService.create_message(
                    recipient_id=user.id,
                    title=f'演出提醒: {perf["performance_name"]}',
                    content=message_content,
                    message_type='reminder',
                    related_object_type='performance_schedule',
                    related_object_id=perf['schedule_id'],
                )
                
                if user.email:
                    EmailService.send_email(
                        to_email=user.email,
                        subject=f'【演出提醒】{perf["performance_name"]}',
                        body=message_content,
                    )
                
                messages_sent += 1
        
        return messages_sent


class WeatherAlertService:
    @staticmethod
    def check_weather_conditions() -> Optional[Dict[str, Any]]:
        return None
    
    @staticmethod
    def send_weather_alert(
        alert_type: str,
        title: str,
        content: str,
        severity: str = 'moderate',
    ) -> int:
        users = User.query.filter_by(status='active').all()
        messages_sent = 0
        
        message_type = 'warning' if severity in ['severe', 'extreme'] else 'notification'
        
        for user in users:
            MessageService.create_message(
                recipient_id=user.id,
                title=f'天气{alert_type}: {title}',
                content=content,
                message_type=message_type,
            )
            
            if user.email:
                EmailService.send_email(
                    to_email=user.email,
                    subject=f'【天气{alert_type}】{title}',
                    body=content,
                )
            
            messages_sent += 1
        
        return messages_sent


class ReservationReminderService:
    @staticmethod
    def get_upcoming_reservations(hours_ahead: int = 1) -> List[Dict[str, Any]]:
        now = datetime.utcnow()
        reminder_time = now + timedelta(hours=hours_ahead)
        
        reservations = VehicleReservation.query.filter(
            VehicleReservation.scheduled_time > now,
            VehicleReservation.scheduled_time <= reminder_time,
            VehicleReservation.status.in_(['pending', 'confirmed']),
        ).all()
        
        results = []
        for res in reservations:
            route = res.route
            vehicle = res.vehicle
            tourist = res.tourist
            
            results.append({
                'reservation_id': res.id,
                'reservation_no': res.reservation_no,
                'tourist_id': res.tourist_id,
                'tourist_email': tourist.email if tourist else None,
                'route_name': route.route_name if route else None,
                'vehicle_name': vehicle.name if vehicle else None,
                'scheduled_time': res.scheduled_time.isoformat(),
                'passenger_count': res.passenger_count,
                'minutes_until': (res.scheduled_time - now).total_seconds() / 60,
            })
        
        return results
    
    @staticmethod
    def send_reservation_reminders() -> int:
        upcoming = ReservationReminderService.get_upcoming_reservations(hours_ahead=1)
        
        if not upcoming:
            return 0
        
        messages_sent = 0
        
        for res in upcoming:
            minutes = int(res['minutes_until'])
            
            message_content = f'''
预约提醒: 您的观光车/游船预约即将开始
预约编号: {res['reservation_no']}
路线: {res['route_name'] or '未指定'}
乘车点: 请前往指定乘车点
预约时间: {res['scheduled_time']}
乘客人数: {res['passenger_count']}人

请提前10分钟到达乘车点，出示二维码登车。
距离预约时间还有约 {minutes} 分钟。
            '''.strip()
            
            MessageService.create_message(
                recipient_id=res['tourist_id'],
                title='预约提醒: 您的观光车/游船即将出发',
                content=message_content,
                message_type='reminder',
                related_object_type='vehicle_reservation',
                related_object_id=res['reservation_id'],
            )
            
            if res['tourist_email']:
                EmailService.send_email(
                    to_email=res['tourist_email'],
                    subject='【预约提醒】您的观光车/游船即将出发',
                    body=message_content,
                )
            
            messages_sent += 1
        
        return messages_sent


class NotificationScheduler:
    @staticmethod
    def run_all_checks() -> Dict[str, int]:
        results = {}
        
        results['crowd_alerts'] = CrowdAlertService.send_crowd_alerts()
        
        results['performance_reminders'] = PerformanceReminderService.send_performance_reminders()
        
        results['reservation_reminders'] = ReservationReminderService.send_reservation_reminders()
        
        results['total'] = sum(results.values())
        
        return results
    
    @staticmethod
    def create_guide_audit_task(achievement_id: int, guide_name: str) -> PendingTask:
        managers = User.query.filter(
            User.user_type.in_(['manager', 'admin']),
            User.status == 'active',
        ).first()
        
        return PendingTaskService.create_task(
            task_type='guide_audit',
            title=f'导游成果待审核 - {guide_name}',
            description=f'导游 {guide_name} 提交了新的成果，请及时审核。',
            priority=1,
            assignee_id=managers.id if managers else None,
            due_time=datetime.utcnow() + timedelta(days=3),
            related_object_type='guide_achievement',
            related_object_id=achievement_id,
        )
