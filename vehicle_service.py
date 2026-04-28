import uuid
import qrcode
import io
import base64
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from collections import defaultdict

from models import (
    db, Vehicle, VehicleRoute, VehicleReservation, User, ScenicSpot
)
from config import Config


class VehicleService:
    @staticmethod
    def get_vehicle_by_id(vehicle_id: int) -> Optional[Vehicle]:
        return Vehicle.query.get(vehicle_id)
    
    @staticmethod
    def get_vehicle_by_no(vehicle_no: str) -> Optional[Vehicle]:
        return Vehicle.query.filter_by(vehicle_no=vehicle_no).first()
    
    @staticmethod
    def get_vehicles_by_type(
        vehicle_type: str,
        status: Optional[str] = None,
    ) -> List[Vehicle]:
        query = Vehicle.query.filter_by(vehicle_type=vehicle_type)
        if status:
            query = query.filter_by(status=status)
        return query.all()
    
    @staticmethod
    def get_available_vehicles(
        vehicle_type: str,
        scheduled_time: datetime,
    ) -> List[Vehicle]:
        reservations = VehicleReservation.query.filter(
            VehicleReservation.vehicle_type == vehicle_type,
            VehicleReservation.scheduled_time == scheduled_time,
            VehicleReservation.status.in_(['pending', 'confirmed']),
        ).all()
        
        reserved_vehicle_ids = {r.vehicle_id for r in reservations if r.vehicle_id}
        
        all_vehicles = Vehicle.query.filter_by(
            vehicle_type=vehicle_type,
            status='active',
            current_status='available',
        ).all()
        
        return [v for v in all_vehicles if v.id not in reserved_vehicle_ids]
    
    @staticmethod
    def create_vehicle(
        vehicle_type: str,
        name: str,
        capacity: int,
        vehicle_no: Optional[str] = None,
    ) -> Vehicle:
        if vehicle_type not in Config.VEHICLE_TYPES:
            raise ValueError(f'无效的车辆类型，可选: {list(Config.VEHICLE_TYPES.keys())}')
        
        if not vehicle_no:
            prefix = {'sightseeing_bus': 'SB', 'electric_car': 'EC', 'cruise': 'CR', 'speedboat': 'SP'}
            vehicle_no = f'{prefix.get(vehicle_type, "V")}{datetime.now().strftime("%Y%m%d")}{uuid.uuid4().hex[:4].upper()}'
        
        existing = Vehicle.query.filter_by(vehicle_no=vehicle_no).first()
        if existing:
            raise ValueError(f'车辆编号 {vehicle_no} 已存在')
        
        vehicle = Vehicle(
            vehicle_no=vehicle_no,
            vehicle_type=vehicle_type,
            name=name,
            capacity=capacity,
            current_status='available',
            status='active',
        )
        db.session.add(vehicle)
        db.session.commit()
        
        return vehicle
    
    @staticmethod
    def update_vehicle_status(vehicle_id: int, new_status: str) -> Vehicle:
        vehicle = Vehicle.query.get(vehicle_id)
        if not vehicle:
            raise ValueError('车辆不存在')
        
        valid_statuses = ['available', 'in_use', 'maintenance', 'out_of_service']
        if new_status not in valid_statuses:
            raise ValueError(f'无效的状态，可选: {valid_statuses}')
        
        vehicle.current_status = new_status
        db.session.commit()
        
        return vehicle


class VehicleRouteService:
    @staticmethod
    def get_route_by_id(route_id: int) -> Optional[VehicleRoute]:
        return VehicleRoute.query.get(route_id)
    
    @staticmethod
    def get_route_by_code(route_code: str) -> Optional[VehicleRoute]:
        return VehicleRoute.query.filter_by(route_code=route_code).first()
    
    @staticmethod
    def get_routes_by_vehicle_type(vehicle_type: str) -> List[VehicleRoute]:
        return VehicleRoute.query.filter_by(
            vehicle_type=vehicle_type,
            status='active',
        ).all()
    
    @staticmethod
    def create_route(
        route_name: str,
        vehicle_type: str,
        price: float,
        start_spot_id: Optional[int] = None,
        end_spot_id: Optional[int] = None,
        stops: Optional[str] = None,
        distance: Optional[float] = None,
        estimated_time: Optional[int] = None,
    ) -> VehicleRoute:
        if vehicle_type not in Config.VEHICLE_TYPES:
            raise ValueError(f'无效的车辆类型，可选: {list(Config.VEHICLE_TYPES.keys())}')
        
        import uuid
        route_code = f'R{vehicle_type[:2].upper()}{datetime.now().strftime("%Y%m%d")}{uuid.uuid4().hex[:4].upper()}'
        
        route = VehicleRoute(
            route_code=route_code,
            route_name=route_name,
            vehicle_type=vehicle_type,
            start_spot_id=start_spot_id,
            end_spot_id=end_spot_id,
            stops=stops,
            distance=distance,
            estimated_time=estimated_time,
            price=price,
            status='active',
        )
        db.session.add(route)
        db.session.commit()
        
        return route


class ReservationService:
    @staticmethod
    def generate_reservation_no() -> str:
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_part = uuid.uuid4().hex[:6].upper()
        return f'RSV{timestamp}{random_part}'
    
    @staticmethod
    def generate_qr_code(reservation_no: str) -> str:
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(reservation_no)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()
        return f'data:image/png;base64,{qr_code_base64}'
    
    @staticmethod
    def get_reservation_by_id(reservation_id: int) -> Optional[VehicleReservation]:
        return VehicleReservation.query.get(reservation_id)
    
    @staticmethod
    def get_reservation_by_no(reservation_no: str) -> Optional[VehicleReservation]:
        return VehicleReservation.query.filter_by(reservation_no=reservation_no).first()
    
    @staticmethod
    def get_user_reservations(
        user_id: int,
        status: Optional[str] = None,
    ) -> List[VehicleReservation]:
        query = VehicleReservation.query.filter_by(tourist_id=user_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(VehicleReservation.scheduled_time.desc()).all()
    
    @staticmethod
    def get_available_slots(
        route_id: int,
        date: datetime,
    ) -> List[Dict[str, Any]]:
        route = VehicleRoute.query.get(route_id)
        if not route or route.status != 'active':
            raise ValueError('线路不存在或已停用')
        
        start_of_day = date.replace(hour=8, minute=0, second=0, microsecond=0)
        end_of_day = date.replace(hour=18, minute=0, second=0, microsecond=0)
        
        vehicles = VehicleService.get_vehicles_by_type(route.vehicle_type, status='active')
        
        time_slots = []
        current = start_of_day
        while current < end_of_day:
            slot_end = current + timedelta(minutes=30)
            
            reservations = VehicleReservation.query.filter(
                VehicleReservation.route_id == route_id,
                VehicleReservation.scheduled_time >= current,
                VehicleReservation.scheduled_time < slot_end,
                VehicleReservation.status.in_(['pending', 'confirmed']),
            ).all()
            
            reserved_passengers = sum(r.passenger_count for r in reservations)
            total_capacity = sum(v.capacity for v in vehicles)
            available_seats = max(0, total_capacity - reserved_passengers)
            
            time_slots.append({
                'start_time': current.isoformat(),
                'end_time': slot_end.isoformat(),
                'total_capacity': total_capacity,
                'reserved_passengers': reserved_passengers,
                'available_seats': available_seats,
            })
            
            current = slot_end
        
        return time_slots
    
    @staticmethod
    def create_reservation(
        tourist_id: int,
        route_id: int,
        scheduled_time: datetime,
        passenger_count: int = 1,
    ) -> Dict[str, Any]:
        user = User.query.get(tourist_id)
        if not user:
            return {'success': False, 'reason': '游客不存在'}
        
        route = VehicleRoute.query.get(route_id)
        if not route or route.status != 'active':
            return {'success': False, 'reason': '线路不存在或已停用'}
        
        if scheduled_time < datetime.utcnow():
            return {'success': False, 'reason': '预约时间不能早于当前时间'}
        
        tourist_level = user.level if user.level in Config.TOURIST_LEVELS else 'regular'
        level_config = Config.TOURIST_LEVELS[tourist_level]
        discount = level_config['discount']
        priority = level_config['priority']
        
        slots = ReservationService.get_available_slots(route_id, scheduled_time)
        current_slot = None
        for slot in slots:
            slot_start = datetime.fromisoformat(slot['start_time'])
            slot_end = datetime.fromisoformat(slot['end_time'])
            if slot_start <= scheduled_time < slot_end:
                current_slot = slot
                break
        
        if not current_slot:
            return {'success': False, 'reason': '所选时间段不可用'}
        
        if current_slot['available_seats'] < passenger_count:
            if priority > 1:
                pass
            else:
                return {
                    'success': False,
                    'reason': f'座位不足，当前可用: {current_slot["available_seats"]}',
                }
        
        price = route.price * passenger_count
        actual_price = price * discount
        
        available_vehicles = VehicleService.get_available_vehicles(
            route.vehicle_type,
            scheduled_time,
        )
        
        selected_vehicle = None
        for vehicle in available_vehicles:
            if vehicle.capacity >= passenger_count:
                selected_vehicle = vehicle
                break
        
        if not selected_vehicle and available_vehicles:
            selected_vehicle = available_vehicles[0]
        
        reservation_no = ReservationService.generate_reservation_no()
        qr_code = ReservationService.generate_qr_code(reservation_no)
        
        reservation = VehicleReservation(
            reservation_no=reservation_no,
            vehicle_id=selected_vehicle.id if selected_vehicle else None,
            route_id=route_id,
            tourist_id=tourist_id,
            tourist_level=tourist_level,
            passenger_count=passenger_count,
            price=price,
            actual_price=actual_price,
            scheduled_time=scheduled_time,
            qr_code=qr_code,
            status='pending',
        )
        db.session.add(reservation)
        db.session.commit()
        
        return {
            'success': True,
            'reservation': reservation.to_dict(),
            'tourist_level': tourist_level,
            'discount_applied': discount,
            'original_price': price,
            'actual_price': actual_price,
        }
    
    @staticmethod
    def confirm_reservation(reservation_id: int) -> Dict[str, Any]:
        reservation = VehicleReservation.query.get(reservation_id)
        if not reservation:
            return {'success': False, 'reason': '预约不存在'}
        
        if reservation.status != 'pending':
            return {'success': False, 'reason': '只有待确认的预约可以确认'}
        
        reservation.status = 'confirmed'
        db.session.commit()
        
        return {
            'success': True,
            'reservation': reservation.to_dict(),
        }
    
    @staticmethod
    def cancel_reservation(reservation_id: int) -> Dict[str, Any]:
        reservation = VehicleReservation.query.get(reservation_id)
        if not reservation:
            return {'success': False, 'reason': '预约不存在'}
        
        if reservation.status not in ['pending', 'confirmed']:
            return {'success': False, 'reason': '该预约无法取消'}
        
        if reservation.scheduled_time < datetime.utcnow() + timedelta(hours=1):
            return {'success': False, 'reason': '出发前1小时内无法取消预约'}
        
        reservation.status = 'cancelled'
        db.session.commit()
        
        return {
            'success': True,
            'reservation': reservation.to_dict(),
        }


class BoardingService:
    @staticmethod
    def scan_qr_code(qr_content: str) -> Dict[str, Any]:
        reservation = VehicleReservation.query.filter_by(reservation_no=qr_content).first()
        
        if not reservation:
            ticket_reservation = VehicleReservation.query.filter(
                VehicleReservation.qr_code.like(f'%{qr_content}%')
            ).first()
            if not ticket_reservation:
                return {'success': False, 'reason': '二维码无效'}
            reservation = ticket_reservation
        
        if reservation.status == 'completed':
            return {'success': False, 'reason': '该预约已使用'}
        elif reservation.status == 'cancelled':
            return {'success': False, 'reason': '该预约已取消'}
        elif reservation.status == 'pending':
            return {'success': False, 'reason': '该预约尚未确认'}
        elif reservation.status != 'confirmed':
            return {'success': False, 'reason': f'预约状态无效: {reservation.status}'}
        
        now = datetime.utcnow()
        time_diff = (reservation.scheduled_time - now).total_seconds() / 60
        
        if time_diff > 30:
            return {'success': False, 'reason': f'预约开始时间还有 {int(time_diff)} 分钟，请稍后再扫码'}
        elif time_diff < -60:
            return {'success': False, 'reason': '预约已过期，请重新预约'}
        
        reservation.actual_departure_time = now
        
        if reservation.vehicle_id:
            vehicle = Vehicle.query.get(reservation.vehicle_id)
            if vehicle:
                vehicle.current_status = 'in_use'
        
        db.session.commit()
        
        return {
            'success': True,
            'message': '登车成功',
            'reservation': reservation.to_dict(),
            'boarding_time': now.isoformat(),
        }
    
    @staticmethod
    def record_arrival(
        reservation_id: int,
        route_trajectory: Optional[str] = None,
    ) -> Dict[str, Any]:
        reservation = VehicleReservation.query.get(reservation_id)
        if not reservation:
            return {'success': False, 'reason': '预约不存在'}
        
        if reservation.actual_departure_time is None:
            return {'success': False, 'reason': '尚未登车，无法记录到达'}
        
        if reservation.status == 'completed':
            return {'success': False, 'reason': '该行程已完成'}
        
        now = datetime.utcnow()
        reservation.actual_arrival_time = now
        
        if reservation.actual_departure_time:
            travel_duration = int((now - reservation.actual_departure_time).total_seconds())
            reservation.travel_duration = travel_duration
        
        if route_trajectory:
            reservation.route_trajectory = route_trajectory
        
        reservation.status = 'completed'
        
        if reservation.vehicle_id:
            vehicle = Vehicle.query.get(reservation.vehicle_id)
            if vehicle:
                vehicle.current_status = 'available'
        
        db.session.commit()
        
        return {
            'success': True,
            'reservation': reservation.to_dict(),
            'arrival_time': now.isoformat(),
            'travel_duration_seconds': reservation.travel_duration,
        }
    
    @staticmethod
    def update_trajectory(
        reservation_id: int,
        latitude: float,
        longitude: float,
    ) -> Dict[str, Any]:
        reservation = VehicleReservation.query.get(reservation_id)
        if not reservation:
            return {'success': False, 'reason': '预约不存在'}
        
        if reservation.actual_departure_time is None:
            return {'success': False, 'reason': '行程尚未开始'}
        
        if reservation.status == 'completed':
            return {'success': False, 'reason': '行程已结束'}
        
        trajectory_point = {
            'timestamp': datetime.utcnow().isoformat(),
            'latitude': latitude,
            'longitude': longitude,
        }
        
        import json
        if reservation.route_trajectory:
            try:
                existing = json.loads(reservation.route_trajectory)
                if isinstance(existing, list):
                    existing.append(trajectory_point)
                    reservation.route_trajectory = json.dumps(existing, ensure_ascii=False)
            except json.JSONDecodeError:
                reservation.route_trajectory = json.dumps([trajectory_point], ensure_ascii=False)
        else:
            reservation.route_trajectory = json.dumps([trajectory_point], ensure_ascii=False)
        
        db.session.commit()
        
        return {
            'success': True,
            'message': '轨迹点已记录',
            'reservation_id': reservation_id,
            'trajectory_point': trajectory_point,
        }


class VehicleStatisticsService:
    @staticmethod
    def get_route_statistics(
        route_id: int,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        if start_time is None:
            start_time = datetime.utcnow() - timedelta(days=30)
        if end_time is None:
            end_time = datetime.utcnow()
        
        route = VehicleRoute.query.get(route_id)
        if not route:
            return {'success': False, 'reason': '线路不存在'}
        
        reservations = VehicleReservation.query.filter(
            VehicleReservation.route_id == route_id,
            VehicleReservation.scheduled_time >= start_time,
            VehicleReservation.scheduled_time <= end_time,
        ).all()
        
        total_reservations = len(reservations)
        completed_reservations = [r for r in reservations if r.status == 'completed']
        total_passengers = sum(r.passenger_count for r in completed_reservations)
        total_revenue = sum(r.actual_price for r in completed_reservations)
        
        durations = [r.travel_duration for r in completed_reservations if r.travel_duration]
        avg_duration = sum(durations) / len(durations) if durations else 0
        
        by_level = defaultdict(int)
        for r in reservations:
            by_level[r.tourist_level] += 1
        
        return {
            'success': True,
            'route_id': route_id,
            'route_name': route.route_name,
            'vehicle_type': route.vehicle_type,
            'statistics': {
                'total_reservations': total_reservations,
                'completed_trips': len(completed_reservations),
                'total_passengers': total_passengers,
                'total_revenue': round(total_revenue, 2),
                'average_duration_seconds': int(avg_duration),
                'by_tourist_level': dict(by_level),
                'time_range': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat(),
                },
            },
        }
    
    @staticmethod
    def get_vehicle_utilization(
        vehicle_id: int,
        start_time: Optional[datetime] = None,
        end_time: Optional[datetime] = None,
    ) -> Dict[str, Any]:
        if start_time is None:
            start_time = datetime.utcnow() - timedelta(days=7)
        if end_time is None:
            end_time = datetime.utcnow()
        
        vehicle = Vehicle.query.get(vehicle_id)
        if not vehicle:
            return {'success': False, 'reason': '车辆不存在'}
        
        reservations = VehicleReservation.query.filter(
            VehicleReservation.vehicle_id == vehicle_id,
            VehicleReservation.scheduled_time >= start_time,
            VehicleReservation.scheduled_time <= end_time,
        ).all()
        
        total_trips = len([r for r in reservations if r.status == 'completed'])
        total_passengers = sum(r.passenger_count for r in reservations if r.status == 'completed')
        total_duration = sum(r.travel_duration or 0 for r in reservations if r.status == 'completed')
        
        total_hours = (end_time - start_time).total_seconds() / 3600
        operating_hours = total_duration / 3600 if total_duration else 0
        utilization_rate = operating_hours / total_hours * 100 if total_hours > 0 else 0
        
        return {
            'success': True,
            'vehicle_id': vehicle_id,
            'vehicle_no': vehicle.vehicle_no,
            'vehicle_type': vehicle.vehicle_type,
            'utilization': {
                'total_trips': total_trips,
                'total_passengers': total_passengers,
                'total_operating_hours': round(operating_hours, 2),
                'utilization_rate': round(utilization_rate, 2),
                'time_range': {
                    'start': start_time.isoformat(),
                    'end': end_time.isoformat(),
                },
            },
        }
