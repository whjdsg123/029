from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any, Tuple
from collections import defaultdict

from models import (
    db, Ticket, TouristTrajectory, ScenicSpot, User, TourGroup, Guide
)
from ticket_service import TicketIssuanceService


class TourCheckinService:
    @staticmethod
    def verify_and_checkin(
        ticket_no: str,
        spot_id: Optional[int] = None,
        checkin_type: str = 'main_gate',
    ) -> Dict[str, Any]:
        ticket = Ticket.query.filter_by(ticket_no=ticket_no).first()
        if not ticket:
            return {'success': False, 'reason': '门票不存在'}
        
        check_result = TicketIssuanceService.check_ticket_valid(ticket_no)
        if not check_result['valid']:
            return {'success': False, 'reason': check_result['reason']}
        
        ticket.status = 'used'
        ticket.checkin_time = datetime.utcnow()
        
        if spot_id:
            spot = ScenicSpot.query.get(spot_id)
            if spot and spot.status == 'open':
                spot.current_visitors += 1
        
        db.session.commit()
        
        return {
            'success': True,
            'message': '入园成功',
            'ticket': ticket.to_dict(),
            'checkin_time': ticket.checkin_time.isoformat(),
        }
    
    @staticmethod
    def get_checkin_statistics(
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
        spot_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        if start_time is None:
            start_time = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
        if end_time is None:
            end_time = datetime.utcnow()
        
        query = Ticket.query.filter(
            Ticket.checkin_time >= start_time,
            Ticket.checkin_time <= end_time,
        )
        
        if spot_id:
            pass
        
        total_checkins = query.count()
        
        by_type = db.session.query(
            Ticket.ticket_type_id,
            db.func.count(Ticket.id)
        ).filter(
            Ticket.checkin_time >= start_time,
            Ticket.checkin_time <= end_time,
        ).group_by(Ticket.ticket_type_id).all()
        
        by_agency = db.session.query(
            Ticket.agency_id,
            db.func.count(Ticket.id)
        ).filter(
            Ticket.checkin_time >= start_time,
            Ticket.checkin_time <= end_time,
            Ticket.agency_id.isnot(None),
        ).group_by(Ticket.agency_id).all()
        
        hourly_stats = defaultdict(int)
        tickets = query.all()
        for ticket in tickets:
            if ticket.checkin_time:
                hour_key = ticket.checkin_time.strftime('%Y-%m-%d %H:00')
                hourly_stats[hour_key] += 1
        
        return {
            'total_checkins': total_checkins,
            'by_ticket_type': {tt_id: count for tt_id, count in by_type},
            'by_agency': {agency_id: count for agency_id, count in by_agency},
            'hourly_stats': dict(hourly_stats),
            'time_range': {
                'start': start_time.isoformat(),
                'end': end_time.isoformat(),
            },
        }


class TouristTrajectoryService:
    @staticmethod
    def record_trajectory(
        tourist_id: Optional[int],
        ticket_id: Optional[int],
        latitude: float,
        longitude: float,
        spot_id: Optional[int] = None,
        accuracy: Optional[float] = None,
        source: str = 'app',
    ) -> TouristTrajectory:
        ticket = None
        user = None
        
        if ticket_id:
            ticket = Ticket.query.get(ticket_id)
            if ticket and ticket.status != 'used':
                raise ValueError('门票未使用，无法记录轨迹')
        
        if tourist_id:
            user = User.query.get(tourist_id)
            if not user:
                raise ValueError('游客不存在')
        
        if spot_id is None:
            spot = TouristTrajectoryService.find_nearest_spot(latitude, longitude)
            if spot:
                spot_id = spot.id
        
        trajectory = TouristTrajectory(
            tourist_id=tourist_id,
            ticket_id=ticket_id,
            spot_id=spot_id,
            latitude=latitude,
            longitude=longitude,
            accuracy=accuracy,
            source=source,
            created_at=datetime.utcnow(),
        )
        db.session.add(trajectory)
        
        if spot_id:
            spot = ScenicSpot.query.get(spot_id)
            if spot and spot.status == 'open':
                pass
        
        db.session.commit()
        
        return trajectory
    
    @staticmethod
    def find_nearest_spot(latitude: float, longitude: float) -> Optional[ScenicSpot]:
        spots = ScenicSpot.query.filter_by(status='open').all()
        
        nearest_spot = None
        min_distance = float('inf')
        
        for spot in spots:
            if spot.latitude is not None and spot.longitude is not None:
                distance = TouristTrajectoryService.calculate_distance(
                    latitude, longitude,
                    spot.latitude, spot.longitude
                )
                if distance < min_distance:
                    min_distance = distance
                    nearest_spot = spot
        
        if min_distance < 0.5:
            return nearest_spot
        return None
    
    @staticmethod
    def calculate_distance(
        lat1: float, lon1: float,
        lat2: float, lon2: float,
    ) -> float:
        import math
        R = 6371.0
        
        lat1_rad = math.radians(lat1)
        lon1_rad = math.radians(lon1)
        lat2_rad = math.radians(lat2)
        lon2_rad = math.radians(lon2)
        
        dlat = lat2_rad - lat1_rad
        dlon = lon2_rad - lon1_rad
        
        a = math.sin(dlat / 2) ** 2 + \
            math.cos(lat1_rad) * math.cos(lat2_rad) * \
            math.sin(dlon / 2) ** 2
        c = 2 * math.atan2(math.sqrt(a), math.sqrt(1 - a))
        
        return R * c
    
    @staticmethod
    def get_tourist_trajectory(
        tourist_id: int,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> List[Dict[str, Any]]:
        query = TouristTrajectory.query.filter_by(tourist_id=tourist_id)
        
        if start_time:
            query = query.filter(TouristTrajectory.created_at >= start_time)
        if end_time:
            query = query.filter(TouristTrajectory.created_at <= end_time)
        
        trajectories = query.order_by(TouristTrajectory.created_at).all()
        
        return [t.to_dict() for t in trajectories]
    
    @staticmethod
    def get_ticket_trajectory(ticket_id: int) -> List[Dict[str, Any]]:
        trajectories = TouristTrajectory.query.filter_by(
            ticket_id=ticket_id
        ).order_by(TouristTrajectory.created_at).all()
        
        return [t.to_dict() for t in trajectories]
    
    @staticmethod
    def analyze_tourist_route(trajectories: List[Dict]) -> Dict[str, Any]:
        if not trajectories:
            return {'success': False, 'reason': '没有轨迹数据'}
        
        sorted_trajectories = sorted(trajectories, key=lambda x: x['created_at'])
        
        spot_sequence = []
        for traj in sorted_trajectories:
            if traj.get('spot_id'):
                spot = ScenicSpot.query.get(traj['spot_id'])
                if spot:
                    spot_info = {
                        'spot_id': spot.id,
                        'spot_name': spot.name,
                        'arrival_time': traj['created_at'],
                        'latitude': traj['latitude'],
                        'longitude': traj['longitude'],
                    }
                    if not spot_sequence or spot_sequence[-1]['spot_id'] != spot.id:
                        spot_sequence.append(spot_info)
        
        time_spent = {}
        for i, spot in enumerate(spot_sequence):
            if i < len(spot_sequence) - 1:
                arrival = datetime.fromisoformat(spot['arrival_time'])
                next_arrival = datetime.fromisoformat(spot_sequence[i + 1]['arrival_time'])
                duration = (next_arrival - arrival).total_seconds() / 60
                time_spent[spot['spot_id']] = {
                    'spot_name': spot['spot_name'],
                    'duration_minutes': round(duration, 2),
                }
        
        total_distance = 0.0
        for i in range(1, len(sorted_trajectories)):
            prev = sorted_trajectories[i - 1]
            curr = sorted_trajectories[i]
            distance = TouristTrajectoryService.calculate_distance(
                prev['latitude'], prev['longitude'],
                curr['latitude'], curr['longitude']
            )
            total_distance += distance
        
        return {
            'success': True,
            'spot_sequence': spot_sequence,
            'time_spent_per_spot': time_spent,
            'total_distance_km': round(total_distance, 3),
            'total_points': len(sorted_trajectories),
        }


class ScenicSpotService:
    @staticmethod
    def get_spot_by_id(spot_id: int) -> Optional[ScenicSpot]:
        return ScenicSpot.query.get(spot_id)
    
    @staticmethod
    def get_all_spots(status: Optional[str] = None) -> List[ScenicSpot]:
        query = ScenicSpot.query
        if status:
            query = query.filter_by(status=status)
        return query.all()
    
    @staticmethod
    def create_spot(
        name: str,
        description: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        area: Optional[float] = None,
        max_capacity: Optional[int] = None,
    ) -> ScenicSpot:
        spot = ScenicSpot(
            name=name,
            description=description,
            latitude=latitude,
            longitude=longitude,
            area=area,
            max_capacity=max_capacity,
            current_visitors=0,
            status='open',
        )
        db.session.add(spot)
        db.session.commit()
        return spot
    
    @staticmethod
    def update_spot_status(spot_id: int, new_status: str) -> ScenicSpot:
        spot = ScenicSpot.query.get(spot_id)
        if not spot:
            raise ValueError('景点不存在')
        
        valid_statuses = ['open', 'closed', 'maintenance', 'full']
        if new_status not in valid_statuses:
            raise ValueError(f'无效的状态，可选: {valid_statuses}')
        
        spot.status = new_status
        db.session.commit()
        return spot
    
    @staticmethod
    def update_visitor_count(spot_id: int, count_change: int) -> int:
        spot = ScenicSpot.query.get(spot_id)
        if not spot:
            raise ValueError('景点不存在')
        
        spot.current_visitors = max(0, spot.current_visitors + count_change)
        
        if spot.max_capacity and spot.current_visitors >= spot.max_capacity:
            spot.status = 'full'
        elif spot.status == 'full' and spot.current_visitors < spot.max_capacity:
            spot.status = 'open'
        
        db.session.commit()
        return spot.current_visitors
    
    @staticmethod
    def check_crowd_status(spot_id: int) -> Dict[str, Any]:
        spot = ScenicSpot.query.get(spot_id)
        if not spot:
            return {'success': False, 'reason': '景点不存在'}
        
        crowd_level = 'low'
        crowd_ratio = 0.0
        
        if spot.max_capacity and spot.max_capacity > 0:
            crowd_ratio = spot.current_visitors / spot.max_capacity
            if crowd_ratio >= 0.9:
                crowd_level = 'critical'
            elif crowd_ratio >= 0.7:
                crowd_level = 'high'
            elif crowd_ratio >= 0.4:
                crowd_level = 'medium'
        
        return {
            'success': True,
            'spot_id': spot.id,
            'spot_name': spot.name,
            'current_visitors': spot.current_visitors,
            'max_capacity': spot.max_capacity,
            'crowd_ratio': round(crowd_ratio, 4),
            'crowd_level': crowd_level,
            'status': spot.status,
        }
    
    @staticmethod
    def get_all_crowd_status() -> List[Dict[str, Any]]:
        spots = ScenicSpot.query.filter(ScenicSpot.status != 'closed').all()
        
        results = []
        for spot in spots:
            status = ScenicSpotService.check_crowd_status(spot.id)
            if status['success']:
                results.append(status)
        
        return sorted(results, key=lambda x: x['crowd_ratio'], reverse=True)


class TourGroupService:
    @staticmethod
    def get_tour_group_by_id(group_id: int) -> Optional[TourGroup]:
        return TourGroup.query.get(group_id)
    
    @staticmethod
    def get_guide_tour_groups(guide_id: int, status: Optional[str] = None) -> List[TourGroup]:
        query = TourGroup.query.filter_by(guide_id=guide_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(TourGroup.start_time.desc()).all()
    
    @staticmethod
    def create_tour_group(
        group_name: str,
        guide_id: Optional[int] = None,
        agency_id: Optional[int] = None,
        tourist_count: int = 0,
        planned_route: Optional[str] = None,
        start_time: Optional[datetime] = None,
    ) -> TourGroup:
        import uuid
        
        group_no = f'G{datetime.now().strftime("%Y%m%d")}{uuid.uuid4().hex[:6].upper()}'
        
        group = TourGroup(
            group_no=group_no,
            guide_id=guide_id,
            agency_id=agency_id,
            group_name=group_name,
            tourist_count=tourist_count,
            planned_route=planned_route,
            start_time=start_time,
            status='pending',
        )
        db.session.add(group)
        db.session.commit()
        
        return group
    
    @staticmethod
    def start_tour(group_id: int, actual_route: Optional[str] = None) -> TourGroup:
        group = TourGroup.query.get(group_id)
        if not group:
            raise ValueError('旅行团不存在')
        
        if group.status != 'pending':
            raise ValueError('只有待开始的旅行团可以启动')
        
        group.status = 'active'
        group.start_time = datetime.utcnow()
        if actual_route:
            group.actual_route = actual_route
        
        db.session.commit()
        
        return group
    
    @staticmethod
    def end_tour(group_id: int) -> TourGroup:
        group = TourGroup.query.get(group_id)
        if not group:
            raise ValueError('旅行团不存在')
        
        if group.status != 'active':
            raise ValueError('只有进行中的旅行团可以结束')
        
        group.status = 'completed'
        group.end_time = datetime.utcnow()
        
        if group.guide_id:
            guide = Guide.query.get(group.guide_id)
            if guide:
                guide.total_groups += 1
        
        db.session.commit()
        
        return group
    
    @staticmethod
    def update_group_route(group_id: int, actual_route: str) -> TourGroup:
        group = TourGroup.query.get(group_id)
        if not group:
            raise ValueError('旅行团不存在')
        
        group.actual_route = actual_route
        db.session.commit()
        
        return group
