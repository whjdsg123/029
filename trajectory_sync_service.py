from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
import logging
import json

from models import db, Ticket, TouristTrajectory, ScenicSpot, User, TourGroup
from ticket_service import TicketIssuanceService
from tour_service import TouristTrajectoryService
from config import Config

logger = logging.getLogger(__name__)


class TrajectorySyncService:
    _last_sync_time = None
    _sync_interval = timedelta(minutes=5)
    
    @classmethod
    def record_trajectory_with_ticket_sync(
        cls,
        ticket_no: str,
        latitude: float,
        longitude: float,
        spot_id: Optional[int] = None,
        accuracy: Optional[float] = None,
        source: str = 'gate_device',
    ) -> Dict[str, Any]:
        ticket = TicketIssuanceService.get_ticket_by_no(ticket_no)
        if not ticket:
            return {
                'success': False,
                'message': '门票不存在',
                'action_taken': None,
            }
        
        result = {
            'success': True,
            'ticket_no': ticket_no,
            'ticket_id': ticket.id,
            'tourist_id': ticket.booker_id,
            'actions': [],
        }
        
        now = datetime.utcnow()
        
        if ticket.status == 'valid':
            check_result = TicketIssuanceService.check_ticket_valid(ticket_no)
            if check_result['valid']:
                ticket.status = 'used'
                ticket.checkin_time = now
                result['actions'].append({
                    'action': 'auto_checkin',
                    'message': '轨迹记录触发自动验票入园',
                    'checkin_time': now.isoformat(),
                })
                logger.info(f"自动验票入园: {ticket_no}")
        
        try:
            tourist_id = ticket.booker_id
            
            if spot_id is None:
                spot = TouristTrajectoryService.find_nearest_spot(latitude, longitude)
                if spot:
                    spot_id = spot.id
            
            trajectory = TouristTrajectory(
                tourist_id=tourist_id,
                ticket_id=ticket.id,
                spot_id=spot_id,
                latitude=latitude,
                longitude=longitude,
                accuracy=accuracy,
                source=source,
                created_at=now,
            )
            db.session.add(trajectory)
            result['actions'].append({
                'action': 'trajectory_recorded',
                'message': '游客轨迹已记录',
                'spot_id': spot_id,
            })
            
            if spot_id:
                spot = ScenicSpot.query.get(spot_id)
                if spot and spot.status == 'open':
                    existing_recent = TouristTrajectory.query.filter(
                        TouristTrajectory.ticket_id == ticket.id,
                        TouristTrajectory.spot_id == spot_id,
                        TouristTrajectory.created_at >= now - timedelta(minutes=30),
                    ).first()
                    
                    if not existing_recent:
                        pass
            
            db.session.commit()
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"轨迹记录失败: {e}")
            result['success'] = False
            result['error'] = str(e)
        
        return result
    
    @classmethod
    def analyze_tourist_route_from_trajectories(
        cls,
        ticket_id: int,
    ) -> Dict[str, Any]:
        ticket = Ticket.query.get(ticket_id)
        if not ticket:
            return {
                'success': False,
                'message': '门票不存在',
            }
        
        trajectories = TouristTrajectoryService.get_ticket_trajectory(ticket_id)
        
        if not trajectories:
            return {
                'success': True,
                'message': '该门票无轨迹记录',
                'ticket_id': ticket_id,
                'route_data': None,
            }
        
        analysis = TouristTrajectoryService.analyze_tourist_route(trajectories)
        
        return {
            'success': True,
            'ticket_id': ticket_id,
            'tourist_name': ticket.tourist_name,
            'checkin_time': ticket.checkin_time.isoformat() if ticket.checkin_time else None,
            'checkout_time': ticket.checkout_time.isoformat() if ticket.checkout_time else None,
            **analysis,
        }
    
    @classmethod
    def sync_expired_tickets(cls) -> Dict[str, Any]:
        now = datetime.utcnow()
        
        expired_valid_tickets = Ticket.query.filter(
            Ticket.status == 'valid',
            Ticket.valid_to < now,
        ).all()
        
        expired_count = 0
        for ticket in expired_valid_tickets:
            ticket.status = 'expired'
            expired_count += 1
        
        db.session.commit()
        
        if expired_count > 0:
            logger.info(f"同步过期门票: {expired_count} 张已标记为过期")
        
        return {
            'success': True,
            'expired_tickets_marked': expired_count,
            'sync_time': now.isoformat(),
        }
    
    @classmethod
    def get_real_time_visitor_distribution(cls) -> Dict[str, Any]:
        now = datetime.utcnow()
        time_threshold = now - timedelta(hours=1)
        
        recent_trajectories = TouristTrajectory.query.filter(
            TouristTrajectory.created_at >= time_threshold,
        ).all()
        
        spot_visitors = defaultdict(set)
        for traj in recent_trajectories:
            if traj.spot_id:
                tourist_key = traj.tourist_id or traj.ticket_id
                spot_visitors[traj.spot_id].add(tourist_key)
        
        all_spots = ScenicSpot.query.all()
        spot_map = {s.id: s for s in all_spots}
        
        distribution = []
        for spot_id, tourist_set in spot_visitors.items():
            spot = spot_map.get(spot_id)
            if spot:
                crowd_ratio = len(tourist_set) / spot.max_capacity if spot.max_capacity else 0
                
                crowd_level = 'low'
                if crowd_ratio >= 0.9:
                    crowd_level = 'critical'
                elif crowd_ratio >= 0.7:
                    crowd_level = 'high'
                elif crowd_ratio >= 0.4:
                    crowd_level = 'medium'
                
                distribution.append({
                    'spot_id': spot_id,
                    'spot_name': spot.name,
                    'current_visitors': len(tourist_set),
                    'max_capacity': spot.max_capacity,
                    'crowd_ratio': round(crowd_ratio, 4),
                    'crowd_level': crowd_level,
                })
        
        total_visitors = sum(len(s) for s in spot_visitors.values())
        
        return {
            'success': True,
            'total_active_visitors': total_visitors,
            'spot_distribution': sorted(distribution, key=lambda x: x['crowd_ratio'], reverse=True),
            'data_time_range': {
                'start': time_threshold.isoformat(),
                'end': now.isoformat(),
            },
        }
    
    @classmethod
    def get_tourist_stay_duration(
        cls,
        ticket_id: int,
    ) -> Dict[str, Any]:
        ticket = Ticket.query.get(ticket_id)
        if not ticket:
            return {
                'success': False,
                'message': '门票不存在',
            }
        
        trajectories = TouristTrajectoryService.get_ticket_trajectory(ticket_id)
        
        if not trajectories:
            checkin_time = ticket.checkin_time
            checkout_time = ticket.checkout_time or datetime.utcnow()
            
            if checkin_time:
                duration = (checkout_time - checkin_time).total_seconds() / 60
                return {
                    'success': True,
                    'ticket_id': ticket_id,
                    'tourist_name': ticket.tourist_name,
                    'checkin_time': checkin_time.isoformat(),
                    'estimated_checkout_time': checkout_time.isoformat(),
                    'estimated_duration_minutes': round(duration, 2),
                    'source': 'ticket_checkin_only',
                }
            else:
                return {
                    'success': True,
                    'message': '该门票无入园记录和轨迹数据',
                    'ticket_id': ticket_id,
                }
        
        sorted_trajectories = sorted(trajectories, key=lambda x: x['created_at'])
        
        first_point = sorted_trajectories[0]
        last_point = sorted_trajectories[-1]
        
        first_time = datetime.fromisoformat(first_point['created_at'])
        last_time = datetime.fromisoformat(last_point['created_at'])
        
        total_duration = (last_time - first_time).total_seconds() / 60
        
        spot_stays = {}
        for i, traj in enumerate(sorted_trajectories):
            if traj['spot_id']:
                spot_id = traj['spot_id']
                if spot_id not in spot_stays:
                    spot_stays[spot_id] = {
                        'first_arrival': traj['created_at'],
                        'last_seen': traj['created_at'],
                        'point_count': 1,
                    }
                else:
                    spot_stays[spot_id]['last_seen'] = traj['created_at']
                    spot_stays[spot_id]['point_count'] += 1
        
        spot_details = []
        for spot_id, stay_data in spot_stays.items():
            spot = ScenicSpot.query.get(spot_id)
            first_time = datetime.fromisoformat(stay_data['first_arrival'])
            last_time = datetime.fromisoformat(stay_data['last_seen'])
            duration = (last_time - first_time).total_seconds() / 60
            
            spot_details.append({
                'spot_id': spot_id,
                'spot_name': spot.name if spot else f'未知景点({spot_id})',
                'first_arrival': stay_data['first_arrival'],
                'last_seen': stay_data['last_seen'],
                'duration_minutes': round(duration, 2),
                'trajectory_points': stay_data['point_count'],
            })
        
        return {
            'success': True,
            'ticket_id': ticket_id,
            'tourist_name': ticket.tourist_name,
            'checkin_time': ticket.checkin_time.isoformat() if ticket.checkin_time else first_point['created_at'],
            'first_trajectory_time': first_point['created_at'],
            'last_trajectory_time': last_point['created_at'],
            'total_duration_minutes': round(total_duration, 2),
            'total_trajectory_points': len(trajectories),
            'spot_stay_details': sorted(spot_details, key=lambda x: x['duration_minutes'], reverse=True),
            'source': 'trajectory_analysis',
        }
    
    @classmethod
    def batch_process_gate_trajectories(
        cls,
        trajectories_data: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        results = []
        success_count = 0
        fail_count = 0
        
        for traj_data in trajectories_data:
            try:
                result = cls.record_trajectory_with_ticket_sync(
                    ticket_no=traj_data['ticket_no'],
                    latitude=traj_data['latitude'],
                    longitude=traj_data['longitude'],
                    spot_id=traj_data.get('spot_id'),
                    accuracy=traj_data.get('accuracy'),
                    source=traj_data.get('source', 'gate_device'),
                )
                
                if result['success']:
                    success_count += 1
                else:
                    fail_count += 1
                
                results.append({
                    'ticket_no': traj_data['ticket_no'],
                    **result,
                })
                
            except Exception as e:
                fail_count += 1
                results.append({
                    'ticket_no': traj_data.get('ticket_no'),
                    'success': False,
                    'error': str(e),
                })
        
        db.session.commit()
        
        return {
            'success': True,
            'total_processed': len(trajectories_data),
            'success_count': success_count,
            'fail_count': fail_count,
            'details': results,
        }
