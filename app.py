from flask import Flask, request, jsonify, g
from flask_cors import CORS
from datetime import datetime, timedelta
from functools import wraps
import jwt

from config import Config
from models import db, User
from ticket_service import (
    TicketService, AgencyCreditService, TicketFrozenService, TicketIssuanceService
)
from tour_service import (
    TourCheckinService, TouristTrajectoryService, ScenicSpotService, TourGroupService
)
from guide_service import (
    GuideService, GuideAchievementService, PlagiarismChecker
)
from vehicle_service import (
    VehicleService, VehicleRouteService, ReservationService, BoardingService, VehicleStatisticsService
)
from notification_service import (
    MessageService, EmailService, PendingTaskService, NotificationScheduler
)


def create_app(config_class=Config):
    app = Flask(__name__)
    app.config.from_object(config_class)
    
    db.init_app(app)
    CORS(app)
    
    def token_required(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            token = None
            if 'Authorization' in request.headers:
                auth_header = request.headers['Authorization']
                if auth_header.startswith('Bearer '):
                    token = auth_header.split(' ')[1]
            
            if not token:
                return jsonify({'success': False, 'message': '缺少认证令牌'}), 401
            
            try:
                data = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
                current_user = User.query.get(data['user_id'])
                if not current_user:
                    return jsonify({'success': False, 'message': '用户不存在'}), 401
                g.current_user = current_user
            except jwt.ExpiredSignatureError:
                return jsonify({'success': False, 'message': '令牌已过期'}), 401
            except jwt.InvalidTokenError:
                return jsonify({'success': False, 'message': '令牌无效'}), 401
            
            return f(*args, **kwargs)
        return decorated
    
    def admin_required(f):
        @wraps(f)
        def decorated(*args, **kwargs):
            if not hasattr(g, 'current_user'):
                return jsonify({'success': False, 'message': '需要登录'}), 401
            if g.current_user.user_type not in ['admin', 'manager']:
                return jsonify({'success': False, 'message': '权限不足'}), 403
            return f(*args, **kwargs)
        return decorated
    
    @app.route('/api/health', methods=['GET'])
    def health_check():
        return jsonify({'status': 'ok', 'timestamp': datetime.utcnow().isoformat()})
    
    @app.route('/api/auth/register', methods=['POST'])
    def register():
        data = request.get_json()
        required_fields = ['username', 'password', 'email']
        
        for field in required_fields:
            if not data.get(field):
                return jsonify({'success': False, 'message': f'缺少必填字段: {field}'}), 400
        
        if User.query.filter_by(username=data['username']).first():
            return jsonify({'success': False, 'message': '用户名已存在'}), 400
        
        if User.query.filter_by(email=data['email']).first():
            return jsonify({'success': False, 'message': '邮箱已被注册'}), 400
        
        user = User(
            username=data['username'],
            email=data['email'],
            phone=data.get('phone'),
            real_name=data.get('real_name'),
            id_card=data.get('id_card'),
            user_type=data.get('user_type', 'tourist'),
            level=data.get('level', 'regular'),
        )
        user.set_password(data['password'])
        
        db.session.add(user)
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': '注册成功',
            'user': user.to_dict()
        }), 201
    
    @app.route('/api/auth/login', methods=['POST'])
    def login():
        data = request.get_json()
        
        if not data.get('username') or not data.get('password'):
            return jsonify({'success': False, 'message': '用户名和密码不能为空'}), 400
        
        user = User.query.filter_by(username=data['username']).first()
        
        if not user or not user.check_password(data['password']):
            return jsonify({'success': False, 'message': '用户名或密码错误'}), 401
        
        if user.status != 'active':
            return jsonify({'success': False, 'message': '账户已被禁用'}), 403
        
        token = jwt.encode({
            'user_id': user.id,
            'exp': datetime.utcnow() + timedelta(hours=24)
        }, app.config['SECRET_KEY'], algorithm='HS256')
        
        return jsonify({
            'success': True,
            'message': '登录成功',
            'token': token,
            'user': user.to_dict()
        })
    
    @app.route('/api/auth/profile', methods=['GET'])
    @token_required
    def get_profile():
        return jsonify({
            'success': True,
            'user': g.current_user.to_dict()
        })
    
    @app.route('/api/ticket-types', methods=['GET'])
    def get_ticket_types():
        status = request.args.get('status')
        ticket_types = TicketService.get_all_ticket_types(status)
        return jsonify({
            'success': True,
            'ticket_types': [tt.to_dict() for tt in ticket_types]
        })
    
    @app.route('/api/ticket-types', methods=['POST'])
    @token_required
    @admin_required
    def create_ticket_type():
        data = request.get_json()
        
        try:
            ticket_type = TicketService.create_ticket_type(
                code=data['code'],
                name=data['name'],
                price=data['price'],
                description=data.get('description'),
                original_price=data.get('original_price'),
                valid_days=data.get('valid_days', 1),
                is_group_ticket=data.get('is_group_ticket', False),
                min_group_size=data.get('min_group_size', 10),
            )
            return jsonify({
                'success': True,
                'message': '门票类型创建成功',
                'ticket_type': ticket_type.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/agencies', methods=['GET'])
    @token_required
    @admin_required
    def get_agencies():
        status = request.args.get('status')
        agencies = AgencyCreditService.get_all_agencies(status)
        return jsonify({
            'success': True,
            'agencies': [a.to_dict() for a in agencies]
        })
    
    @app.route('/api/agencies', methods=['POST'])
    @token_required
    @admin_required
    def create_agency():
        data = request.get_json()
        
        try:
            agency = AgencyCreditService.create_agency(
                name=data['name'],
                license_no=data['license_no'],
                contact_person=data.get('contact_person'),
                contact_phone=data.get('contact_phone'),
                email=data.get('email'),
                address=data.get('address'),
                credit_limit=data.get('credit_limit', 100000.0),
            )
            return jsonify({
                'success': True,
                'message': '旅行社创建成功',
                'agency': agency.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/ticket-frozen', methods=['POST'])
    @token_required
    @admin_required
    def freeze_tickets():
        data = request.get_json()
        
        try:
            valid_from = datetime.fromisoformat(data['valid_from']) if data.get('valid_from') else datetime.utcnow()
            valid_to = datetime.fromisoformat(data['valid_to']) if data.get('valid_to') else (datetime.utcnow() + timedelta(days=30))
            
            frozen_record = TicketFrozenService.freeze_tickets(
                agency_id=data['agency_id'],
                ticket_type_id=data['ticket_type_id'],
                quantity=data['quantity'],
                valid_from=valid_from,
                valid_to=valid_to,
            )
            return jsonify({
                'success': True,
                'message': '门票冻结成功',
                'frozen_record': frozen_record.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/ticket-frozen/<int:agency_id>/available', methods=['GET'])
    @token_required
    def check_available_quantity(agency_id):
        ticket_type_id = request.args.get('ticket_type_id', type=int)
        if not ticket_type_id:
            return jsonify({'success': False, 'message': '缺少门票类型ID'}), 400
        
        available = TicketFrozenService.get_available_quantity(
            agency_id, ticket_type_id
        )
        return jsonify({
            'success': True,
            'agency_id': agency_id,
            'ticket_type_id': ticket_type_id,
            'available_quantity': available
        })
    
    @app.route('/api/tickets/issue-individual', methods=['POST'])
    @token_required
    def issue_individual_ticket():
        data = request.get_json()
        
        try:
            ticket = TicketIssuanceService.issue_individual_ticket(
                ticket_type_id=data['ticket_type_id'],
                tourist_name=data['tourist_name'],
                tourist_id_card=data['tourist_id_card'],
                tourist_phone=data.get('tourist_phone'),
                booker_id=g.current_user.id,
            )
            return jsonify({
                'success': True,
                'message': '门票发售成功',
                'ticket': ticket.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/tickets/issue-group', methods=['POST'])
    @token_required
    def issue_group_ticket():
        data = request.get_json()
        
        try:
            valid_from = datetime.fromisoformat(data['valid_from']) if data.get('valid_from') else None
            
            tickets = TicketIssuanceService.issue_group_ticket(
                agency_id=data['agency_id'],
                ticket_type_id=data['ticket_type_id'],
                quantity=data['quantity'],
                tourist_names=data['tourist_names'],
                booker_id=g.current_user.id,
                valid_from=valid_from,
            )
            return jsonify({
                'success': True,
                'message': f'成功发售 {len(tickets)} 张团体票',
                'tickets': [t.to_dict() for t in tickets]
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/tickets/<string:ticket_no>/check', methods=['GET'])
    @token_required
    def check_ticket_valid(ticket_no):
        result = TicketIssuanceService.check_ticket_valid(ticket_no)
        return jsonify(result)
    
    @app.route('/api/tickets/<string:ticket_no>/checkin', methods=['POST'])
    @token_required
    def checkin_ticket(ticket_no):
        result = TicketIssuanceService.checkin_ticket(ticket_no)
        
        if result['success']:
            tourist_id = g.current_user.id
            ticket = TicketIssuanceService.get_ticket_by_no(ticket_no)
            if ticket:
                try:
                    spot_id = request.json.get('spot_id') if request.is_json else None
                    TouristTrajectoryService.record_trajectory(
                        tourist_id=tourist_id,
                        ticket_id=ticket.id,
                        latitude=request.json.get('latitude') if request.is_json else None,
                        longitude=request.json.get('longitude') if request.is_json else None,
                        spot_id=spot_id,
                    )
                except:
                    pass
        
        return jsonify(result)
    
    @app.route('/api/tickets/my', methods=['GET'])
    @token_required
    def get_my_tickets():
        status = request.args.get('status')
        tickets = TicketIssuanceService.get_user_tickets(g.current_user.id, status)
        return jsonify({
            'success': True,
            'tickets': [t.to_dict() for t in tickets]
        })
    
    @app.route('/api/scenic-spots', methods=['GET'])
    def get_scenic_spots():
        status = request.args.get('status')
        spots = ScenicSpotService.get_all_spots(status)
        return jsonify({
            'success': True,
            'spots': [s.to_dict() for s in spots]
        })
    
    @app.route('/api/scenic-spots', methods=['POST'])
    @token_required
    @admin_required
    def create_scenic_spot():
        data = request.get_json()
        
        spot = ScenicSpotService.create_spot(
            name=data['name'],
            description=data.get('description'),
            latitude=data.get('latitude'),
            longitude=data.get('longitude'),
            area=data.get('area'),
            max_capacity=data.get('max_capacity'),
        )
        return jsonify({
            'success': True,
            'message': '景点创建成功',
            'spot': spot.to_dict()
        }), 201
    
    @app.route('/api/scenic-spots/<int:spot_id>/crowd-status', methods=['GET'])
    def get_crowd_status(spot_id):
        status = ScenicSpotService.check_crowd_status(spot_id)
        return jsonify(status)
    
    @app.route('/api/scenic-spots/crowd-alert', methods=['GET'])
    def get_all_crowd_alerts():
        from notification_service import CrowdAlertService
        alerts = CrowdAlertService.check_crowd_levels()
        return jsonify({
            'success': True,
            'alerts': alerts
        })
    
    @app.route('/api/trajectories', methods=['POST'])
    @token_required
    def record_trajectory():
        data = request.get_json()
        
        try:
            trajectory = TouristTrajectoryService.record_trajectory(
                tourist_id=g.current_user.id,
                ticket_id=data.get('ticket_id'),
                latitude=data['latitude'],
                longitude=data['longitude'],
                spot_id=data.get('spot_id'),
                accuracy=data.get('accuracy'),
                source=data.get('source', 'app'),
            )
            return jsonify({
                'success': True,
                'message': '轨迹记录成功',
                'trajectory': trajectory.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/trajectories/my', methods=['GET'])
    @token_required
    def get_my_trajectories():
        start_time = request.args.get('start_time')
        end_time = request.args.get('end_time')
        
        start = datetime.fromisoformat(start_time) if start_time else None
        end = datetime.fromisoformat(end_time) if end_time else None
        
        trajectories = TouristTrajectoryService.get_tourist_trajectory(
            g.current_user.id, start, end
        )
        return jsonify({
            'success': True,
            'trajectories': trajectories
        })
    
    @app.route('/api/guides', methods=['GET'])
    def get_guides():
        status = request.args.get('status')
        guides = GuideService.get_all_guides(status)
        return jsonify({
            'success': True,
            'guides': [g.to_dict() for g in guides]
        })
    
    @app.route('/api/guides', methods=['POST'])
    @token_required
    def create_guide():
        data = request.get_json()
        
        try:
            guide = GuideService.create_guide(
                user_id=g.current_user.id,
                license_no=data.get('license_no'),
                level=data.get('level', 'junior'),
                specialization=data.get('specialization'),
                languages=data.get('languages'),
            )
            return jsonify({
                'success': True,
                'message': '导游注册成功',
                'guide': guide.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/guide-achievements', methods=['POST'])
    @token_required
    def create_achievement_draft():
        data = request.get_json()
        
        guide = GuideService.get_guide_by_user_id(g.current_user.id)
        if not guide:
            return jsonify({'success': False, 'message': '您不是导游'}), 403
        
        try:
            achievement = GuideAchievementService.create_draft(
                guide_id=guide.id,
                achievement_type=data['achievement_type'],
                title=data['title'],
                content=data['content'],
                tour_group_id=data.get('tour_group_id'),
                review_count=data.get('review_count', 0),
                average_rating=data.get('average_rating', 5.0),
            )
            return jsonify({
                'success': True,
                'message': '成果草稿创建成功',
                'achievement': achievement.to_dict()
            }), 201
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/guide-achievements/<int:achievement_id>/submit', methods=['POST'])
    @token_required
    def submit_achievement(achievement_id):
        achievement = GuideAchievementService.get_achievement_by_id(achievement_id)
        if not achievement:
            return jsonify({'success': False, 'message': '成果不存在'}), 404
        
        guide = GuideService.get_guide_by_user_id(g.current_user.id)
        if not guide or achievement.guide_id != guide.id:
            return jsonify({'success': False, 'message': '权限不足'}), 403
        
        result = GuideAchievementService.submit_for_audit(achievement_id)
        
        if result['success']:
            from notification_service import NotificationScheduler
            guide_info = GuideService.get_guide_by_id(achievement.guide_id)
            if guide_info:
                NotificationScheduler.create_guide_audit_task(
                    achievement_id,
                    guide_info.user.real_name if guide_info.user else '未知导游'
                )
        
        return jsonify(result)
    
    @app.route('/api/guide-achievements/pending-audit', methods=['GET'])
    @token_required
    @admin_required
    def get_pending_audits():
        achievements = GuideAchievementService.get_pending_audits()
        return jsonify({
            'success': True,
            'achievements': [a.to_dict() for a in achievements]
        })
    
    @app.route('/api/guide-achievements/<int:achievement_id>/audit', methods=['POST'])
    @token_required
    @admin_required
    def audit_achievement(achievement_id):
        data = request.get_json()
        
        result = GuideAchievementService.audit_achievement(
            achievement_id=achievement_id,
            auditor_id=g.current_user.id,
            approved=data.get('approved', True),
            comment=data.get('comment'),
        )
        
        return jsonify(result)
    
    @app.route('/api/vehicles', methods=['GET'])
    def get_vehicles():
        vehicle_type = request.args.get('vehicle_type')
        status = request.args.get('status')
        
        if vehicle_type:
            vehicles = VehicleService.get_vehicles_by_type(vehicle_type, status)
        else:
            from models import Vehicle
            query = Vehicle.query
            if status:
                query = query.filter_by(status=status)
            vehicles = query.all()
        
        return jsonify({
            'success': True,
            'vehicles': [v.to_dict() for v in vehicles]
        })
    
    @app.route('/api/vehicle-routes', methods=['GET'])
    def get_routes():
        vehicle_type = request.args.get('vehicle_type')
        
        if vehicle_type:
            routes = VehicleRouteService.get_routes_by_vehicle_type(vehicle_type)
        else:
            from models import VehicleRoute
            routes = VehicleRoute.query.filter_by(status='active').all()
        
        return jsonify({
            'success': True,
            'routes': [r.to_dict() for r in routes]
        })
    
    @app.route('/api/vehicle-routes/<int:route_id>/slots', methods=['GET'])
    def get_available_slots(route_id):
        date_str = request.args.get('date')
        if not date_str:
            date = datetime.utcnow()
        else:
            date = datetime.fromisoformat(date_str)
        
        try:
            slots = ReservationService.get_available_slots(route_id, date)
            return jsonify({
                'success': True,
                'route_id': route_id,
                'date': date.isoformat(),
                'slots': slots
            })
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/vehicle-reservations', methods=['POST'])
    @token_required
    def create_reservation():
        data = request.get_json()
        
        try:
            scheduled_time = datetime.fromisoformat(data['scheduled_time'])
            
            result = ReservationService.create_reservation(
                tourist_id=g.current_user.id,
                route_id=data['route_id'],
                scheduled_time=scheduled_time,
                passenger_count=data.get('passenger_count', 1),
            )
            
            if result['success'] and g.current_user.email:
                reservation = ReservationService.get_reservation_by_no(result['reservation']['reservation_no'])
                if reservation:
                    EmailService.send_reservation_email(reservation, g.current_user.email)
            
            return jsonify(result)
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
    
    @app.route('/api/vehicle-reservations/my', methods=['GET'])
    @token_required
    def get_my_reservations():
        status = request.args.get('status')
        reservations = ReservationService.get_user_reservations(g.current_user.id, status)
        return jsonify({
            'success': True,
            'reservations': [r.to_dict() for r in reservations]
        })
    
    @app.route('/api/vehicle-reservations/<int:reservation_id>/confirm', methods=['POST'])
    @token_required
    def confirm_reservation(reservation_id):
        reservation = ReservationService.get_reservation_by_id(reservation_id)
        if not reservation:
            return jsonify({'success': False, 'message': '预约不存在'}), 404
        
        if reservation.tourist_id != g.current_user.id and g.current_user.user_type not in ['admin', 'manager']:
            return jsonify({'success': False, 'message': '权限不足'}), 403
        
        result = ReservationService.confirm_reservation(reservation_id)
        return jsonify(result)
    
    @app.route('/api/vehicle-reservations/<int:reservation_id>/cancel', methods=['POST'])
    @token_required
    def cancel_reservation(reservation_id):
        reservation = ReservationService.get_reservation_by_id(reservation_id)
        if not reservation:
            return jsonify({'success': False, 'message': '预约不存在'}), 404
        
        if reservation.tourist_id != g.current_user.id and g.current_user.user_type not in ['admin', 'manager']:
            return jsonify({'success': False, 'message': '权限不足'}), 403
        
        result = ReservationService.cancel_reservation(reservation_id)
        return jsonify(result)
    
    @app.route('/api/boarding/scan', methods=['POST'])
    @token_required
    def scan_qr_code():
        data = request.get_json()
        qr_content = data.get('qr_code') or data.get('qr_content')
        
        if not qr_content:
            return jsonify({'success': False, 'message': '缺少二维码内容'}), 400
        
        result = BoardingService.scan_qr_code(qr_content)
        return jsonify(result)
    
    @app.route('/api/boarding/<int:reservation_id>/arrival', methods=['POST'])
    @token_required
    def record_arrival(reservation_id):
        data = request.get_json()
        
        result = BoardingService.record_arrival(
            reservation_id=reservation_id,
            route_trajectory=data.get('route_trajectory'),
        )
        return jsonify(result)
    
    @app.route('/api/messages', methods=['GET'])
    @token_required
    def get_messages():
        message_type = request.args.get('message_type')
        is_read = request.args.get('is_read')
        limit = request.args.get('limit', 50, type=int)
        
        is_read_bool = None
        if is_read is not None:
            is_read_bool = is_read.lower() == 'true'
        
        messages = MessageService.get_user_messages(
            g.current_user.id, message_type, is_read_bool, limit
        )
        
        unread_count = MessageService.get_unread_count(g.current_user.id)
        
        return jsonify({
            'success': True,
            'unread_count': unread_count,
            'messages': [m.to_dict() for m in messages]
        })
    
    @app.route('/api/messages/<int:message_id>/read', methods=['POST'])
    @token_required
    def mark_message_read(message_id):
        message = MessageService.get_message_by_id(message_id)
        if not message or message.recipient_id != g.current_user.id:
            return jsonify({'success': False, 'message': '消息不存在或权限不足'}), 404
        
        MessageService.mark_as_read(message_id)
        return jsonify({'success': True, 'message': '已标记为已读'})
    
    @app.route('/api/messages/read-all', methods=['POST'])
    @token_required
    def mark_all_messages_read():
        count = MessageService.mark_all_as_read(g.current_user.id)
        return jsonify({
            'success': True,
            'message': f'已标记 {count} 条消息为已读',
            'count': count
        })
    
    @app.route('/api/pending-tasks', methods=['GET'])
    @token_required
    def get_pending_tasks():
        status = request.args.get('status')
        limit = request.args.get('limit', 50, type=int)
        
        if g.current_user.user_type in ['admin', 'manager']:
            from notification_service import PendingTaskService
            tasks = PendingTaskService.get_pending_tasks() if not status else PendingTaskService.get_user_tasks(g.current_user.id, status, limit)
        else:
            from notification_service import PendingTaskService
            tasks = PendingTaskService.get_user_tasks(g.current_user.id, status, limit)
        
        return jsonify({
            'success': True,
            'tasks': [t.to_dict() for t in tasks]
        })
    
    @app.route('/api/pending-tasks/<int:task_id>/complete', methods=['POST'])
    @token_required
    def complete_task(task_id):
        data = request.get_json()
        
        from notification_service import PendingTaskService
        task = PendingTaskService.get_task_by_id(task_id)
        
        if not task:
            return jsonify({'success': False, 'message': '任务不存在'}), 404
        
        if task.assignee_id != g.current_user.id and g.current_user.user_type not in ['admin', 'manager']:
            return jsonify({'success': False, 'message': '权限不足'}), 403
        
        PendingTaskService.complete_task(task_id, data.get('comment') if data else None)
        return jsonify({'success': True, 'message': '任务已完成'})
    
    @app.route('/api/notifications/run-checks', methods=['POST'])
    @token_required
    @admin_required
    def run_notification_checks():
        results = NotificationScheduler.run_all_checks()
        return jsonify({
            'success': True,
            'results': results
        })
    
    @app.route('/api/statistics/checkins', methods=['GET'])
    @token_required
    @admin_required
    def get_checkin_statistics():
        start_time = request.args.get('start_time')
        end_time = request.args.get('end_time')
        spot_id = request.args.get('spot_id', type=int)
        
        start = datetime.fromisoformat(start_time) if start_time else None
        end = datetime.fromisoformat(end_time) if end_time else None
        
        stats = TourCheckinService.get_checkin_statistics(start, end, spot_id)
        return jsonify({
            'success': True,
            'statistics': stats
        })
    
    @app.route('/api/statistics/vehicle-route/<int:route_id>', methods=['GET'])
    @token_required
    @admin_required
    def get_route_statistics(route_id):
        start_time = request.args.get('start_time')
        end_time = request.args.get('end_time')
        
        start = datetime.fromisoformat(start_time) if start_time else None
        end = datetime.fromisoformat(end_time) if end_time else None
        
        stats = VehicleStatisticsService.get_route_statistics(route_id, start, end)
        return jsonify(stats)
    
    return app


app = create_app()

with app.app_context():
    db.create_all()

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)
