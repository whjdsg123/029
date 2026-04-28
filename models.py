from datetime import datetime
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash

db = SQLAlchemy()

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    phone = db.Column(db.String(20))
    real_name = db.Column(db.String(50))
    id_card = db.Column(db.String(18))
    user_type = db.Column(db.String(20), default='tourist')
    level = db.Column(db.String(20), default='regular')
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'phone': self.phone,
            'real_name': self.real_name,
            'user_type': self.user_type,
            'level': self.level,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class TravelAgency(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    license_no = db.Column(db.String(50), unique=True, nullable=False)
    contact_person = db.Column(db.String(50))
    contact_phone = db.Column(db.String(20))
    email = db.Column(db.String(120))
    address = db.Column(db.String(200))
    credit_limit = db.Column(db.Float, default=100000)
    used_credit = db.Column(db.Float, default=0)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'license_no': self.license_no,
            'contact_person': self.contact_person,
            'contact_phone': self.contact_phone,
            'email': self.email,
            'address': self.address,
            'credit_limit': self.credit_limit,
            'used_credit': self.used_credit,
            'available_credit': self.credit_limit - self.used_credit,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class ScenicSpot(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    latitude = db.Column(db.Float)
    longitude = db.Column(db.Float)
    area = db.Column(db.Float)
    max_capacity = db.Column(db.Integer)
    current_visitors = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='open')
    opening_time = db.Column(db.Time)
    closing_time = db.Column(db.Time)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'area': self.area,
            'max_capacity': self.max_capacity,
            'current_visitors': self.current_visitors,
            'status': self.status,
            'opening_time': str(self.opening_time) if self.opening_time else None,
            'closing_time': str(self.closing_time) if self.closing_time else None,
        }

class TicketType(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    price = db.Column(db.Float, nullable=False)
    original_price = db.Column(db.Float)
    valid_days = db.Column(db.Integer, default=1)
    is_group_ticket = db.Column(db.Boolean, default=False)
    min_group_size = db.Column(db.Integer, default=10)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'name': self.name,
            'description': self.description,
            'price': self.price,
            'original_price': self.original_price,
            'valid_days': self.valid_days,
            'is_group_ticket': self.is_group_ticket,
            'min_group_size': self.min_group_size,
            'status': self.status,
        }

class Ticket(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    ticket_no = db.Column(db.String(50), unique=True, nullable=False)
    ticket_type_id = db.Column(db.Integer, db.ForeignKey('ticket_type.id'), nullable=False)
    tourist_name = db.Column(db.String(50))
    tourist_id_card = db.Column(db.String(18))
    tourist_phone = db.Column(db.String(20))
    price = db.Column(db.Float, nullable=False)
    discount = db.Column(db.Float, default=1.0)
    actual_price = db.Column(db.Float, nullable=False)
    agency_id = db.Column(db.Integer, db.ForeignKey('travel_agency.id'))
    booker_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    status = db.Column(db.String(20), default='valid')
    valid_from = db.Column(db.DateTime)
    valid_to = db.Column(db.DateTime)
    checkin_time = db.Column(db.DateTime)
    checkout_time = db.Column(db.DateTime)
    qr_code = db.Column(db.String(256))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    ticket_type = db.relationship('TicketType', backref='tickets')
    agency = db.relationship('TravelAgency', backref='tickets')
    booker = db.relationship('User', backref='tickets_booked')
    
    def to_dict(self):
        return {
            'id': self.id,
            'ticket_no': self.ticket_no,
            'ticket_type_id': self.ticket_type_id,
            'tourist_name': self.tourist_name,
            'tourist_phone': self.tourist_phone,
            'price': self.price,
            'discount': self.discount,
            'actual_price': self.actual_price,
            'agency_id': self.agency_id,
            'booker_id': self.booker_id,
            'status': self.status,
            'valid_from': self.valid_from.isoformat() if self.valid_from else None,
            'valid_to': self.valid_to.isoformat() if self.valid_to else None,
            'checkin_time': self.checkin_time.isoformat() if self.checkin_time else None,
            'checkout_time': self.checkout_time.isoformat() if self.checkout_time else None,
            'qr_code': self.qr_code,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class TicketFrozen(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    agency_id = db.Column(db.Integer, db.ForeignKey('travel_agency.id'), nullable=False)
    ticket_type_id = db.Column(db.Integer, db.ForeignKey('ticket_type.id'), nullable=False)
    quantity = db.Column(db.Integer, nullable=False)
    frozen_quantity = db.Column(db.Integer, default=0)
    used_quantity = db.Column(db.Integer, default=0)
    valid_from = db.Column(db.DateTime, nullable=False)
    valid_to = db.Column(db.DateTime, nullable=False)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    agency = db.relationship('TravelAgency', backref='ticket_frozen')
    ticket_type = db.relationship('TicketType', backref='ticket_frozen')
    
    def to_dict(self):
        return {
            'id': self.id,
            'agency_id': self.agency_id,
            'ticket_type_id': self.ticket_type_id,
            'quantity': self.quantity,
            'frozen_quantity': self.frozen_quantity,
            'used_quantity': self.used_quantity,
            'remaining_quantity': self.quantity - self.used_quantity,
            'valid_from': self.valid_from.isoformat() if self.valid_from else None,
            'valid_to': self.valid_to.isoformat() if self.valid_to else None,
            'status': self.status,
        }

class Guide(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    guide_no = db.Column(db.String(50), unique=True, nullable=False)
    license_no = db.Column(db.String(50), unique=True)
    level = db.Column(db.String(20), default='junior')
    specialization = db.Column(db.String(200))
    languages = db.Column(db.String(200))
    rating = db.Column(db.Float, default=5.0)
    total_groups = db.Column(db.Integer, default=0)
    total_reviews = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    user = db.relationship('User', backref='guide_profile')
    
    def to_dict(self):
        return {
            'id': self.id,
            'user_id': self.user_id,
            'guide_no': self.guide_no,
            'license_no': self.license_no,
            'level': self.level,
            'specialization': self.specialization,
            'languages': self.languages,
            'rating': self.rating,
            'total_groups': self.total_groups,
            'total_reviews': self.total_reviews,
            'status': self.status,
        }

class TourGroup(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    group_no = db.Column(db.String(50), unique=True, nullable=False)
    guide_id = db.Column(db.Integer, db.ForeignKey('guide.id'))
    agency_id = db.Column(db.Integer, db.ForeignKey('travel_agency.id'))
    group_name = db.Column(db.String(100))
    tourist_count = db.Column(db.Integer, default=0)
    planned_route = db.Column(db.Text)
    actual_route = db.Column(db.Text)
    start_time = db.Column(db.DateTime)
    end_time = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    guide = db.relationship('Guide', backref='tour_groups')
    agency = db.relationship('TravelAgency', backref='tour_groups')
    
    def to_dict(self):
        return {
            'id': self.id,
            'group_no': self.group_no,
            'guide_id': self.guide_id,
            'agency_id': self.agency_id,
            'group_name': self.group_name,
            'tourist_count': self.tourist_count,
            'planned_route': self.planned_route,
            'actual_route': self.actual_route,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'status': self.status,
        }

class GuideAchievement(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    guide_id = db.Column(db.Integer, db.ForeignKey('guide.id'), nullable=False)
    tour_group_id = db.Column(db.Integer, db.ForeignKey('tour_group.id'))
    achievement_type = db.Column(db.String(20), nullable=False)
    title = db.Column(db.String(200))
    content = db.Column(db.Text)
    review_count = db.Column(db.Integer, default=0)
    average_rating = db.Column(db.Float, default=5.0)
    content_hash = db.Column(db.String(64))
    is_duplicate = db.Column(db.Boolean, default=False)
    duplicate_of_id = db.Column(db.Integer, db.ForeignKey('guide_achievement.id'))
    audit_status = db.Column(db.String(20), default='draft')
    auditor_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    audit_comment = db.Column(db.Text)
    audit_time = db.Column(db.DateTime)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    guide = db.relationship('Guide', backref='achievements')
    tour_group = db.relationship('TourGroup', backref='achievements')
    auditor = db.relationship('User', backref='audited_achievements')
    
    def to_dict(self):
        return {
            'id': self.id,
            'guide_id': self.guide_id,
            'tour_group_id': self.tour_group_id,
            'achievement_type': self.achievement_type,
            'title': self.title,
            'content': self.content,
            'review_count': self.review_count,
            'average_rating': self.average_rating,
            'is_duplicate': self.is_duplicate,
            'duplicate_of_id': self.duplicate_of_id,
            'audit_status': self.audit_status,
            'auditor_id': self.auditor_id,
            'audit_comment': self.audit_comment,
            'audit_time': self.audit_time.isoformat() if self.audit_time else None,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class Vehicle(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    vehicle_no = db.Column(db.String(50), unique=True, nullable=False)
    vehicle_type = db.Column(db.String(20), nullable=False)
    name = db.Column(db.String(100))
    capacity = db.Column(db.Integer, default=0)
    current_status = db.Column(db.String(20), default='available')
    last_maintenance = db.Column(db.DateTime)
    next_maintenance = db.Column(db.DateTime)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'vehicle_no': self.vehicle_no,
            'vehicle_type': self.vehicle_type,
            'name': self.name,
            'capacity': self.capacity,
            'current_status': self.current_status,
            'last_maintenance': self.last_maintenance.isoformat() if self.last_maintenance else None,
            'next_maintenance': self.next_maintenance.isoformat() if self.next_maintenance else None,
            'status': self.status,
        }

class VehicleRoute(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    route_code = db.Column(db.String(50), unique=True, nullable=False)
    route_name = db.Column(db.String(100), nullable=False)
    vehicle_type = db.Column(db.String(20), nullable=False)
    start_spot_id = db.Column(db.Integer, db.ForeignKey('scenic_spot.id'))
    end_spot_id = db.Column(db.Integer, db.ForeignKey('scenic_spot.id'))
    stops = db.Column(db.Text)
    distance = db.Column(db.Float)
    estimated_time = db.Column(db.Integer)
    price = db.Column(db.Float, nullable=False)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    start_spot = db.relationship('ScenicSpot', foreign_keys=[start_spot_id], backref='routes_as_start')
    end_spot = db.relationship('ScenicSpot', foreign_keys=[end_spot_id], backref='routes_as_end')
    
    def to_dict(self):
        return {
            'id': self.id,
            'route_code': self.route_code,
            'route_name': self.route_name,
            'vehicle_type': self.vehicle_type,
            'start_spot_id': self.start_spot_id,
            'end_spot_id': self.end_spot_id,
            'stops': self.stops,
            'distance': self.distance,
            'estimated_time': self.estimated_time,
            'price': self.price,
            'status': self.status,
        }

class VehicleReservation(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    reservation_no = db.Column(db.String(50), unique=True, nullable=False)
    vehicle_id = db.Column(db.Integer, db.ForeignKey('vehicle.id'))
    route_id = db.Column(db.Integer, db.ForeignKey('vehicle_route.id'))
    tourist_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    tourist_level = db.Column(db.String(20), default='regular')
    passenger_count = db.Column(db.Integer, default=1)
    price = db.Column(db.Float, nullable=False)
    actual_price = db.Column(db.Float, nullable=False)
    scheduled_time = db.Column(db.DateTime, nullable=False)
    actual_departure_time = db.Column(db.DateTime)
    actual_arrival_time = db.Column(db.DateTime)
    route_trajectory = db.Column(db.Text)
    travel_duration = db.Column(db.Integer)
    qr_code = db.Column(db.String(256))
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    vehicle = db.relationship('Vehicle', backref='reservations')
    route = db.relationship('VehicleRoute', backref='reservations')
    tourist = db.relationship('User', backref='vehicle_reservations')
    
    def to_dict(self):
        return {
            'id': self.id,
            'reservation_no': self.reservation_no,
            'vehicle_id': self.vehicle_id,
            'route_id': self.route_id,
            'tourist_id': self.tourist_id,
            'tourist_level': self.tourist_level,
            'passenger_count': self.passenger_count,
            'price': self.price,
            'actual_price': self.actual_price,
            'scheduled_time': self.scheduled_time.isoformat() if self.scheduled_time else None,
            'actual_departure_time': self.actual_departure_time.isoformat() if self.actual_departure_time else None,
            'actual_arrival_time': self.actual_arrival_time.isoformat() if self.actual_arrival_time else None,
            'route_trajectory': self.route_trajectory,
            'travel_duration': self.travel_duration,
            'qr_code': self.qr_code,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class TouristTrajectory(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    tourist_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    ticket_id = db.Column(db.Integer, db.ForeignKey('ticket.id'))
    spot_id = db.Column(db.Integer, db.ForeignKey('scenic_spot.id'))
    latitude = db.Column(db.Float, nullable=False)
    longitude = db.Column(db.Float, nullable=False)
    accuracy = db.Column(db.Float)
    source = db.Column(db.String(20), default='app')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    tourist = db.relationship('User', backref='trajectories')
    ticket = db.relationship('Ticket', backref='trajectories')
    spot = db.relationship('ScenicSpot', backref='visitor_trajectories')
    
    def to_dict(self):
        return {
            'id': self.id,
            'tourist_id': self.tourist_id,
            'ticket_id': self.ticket_id,
            'spot_id': self.spot_id,
            'latitude': self.latitude,
            'longitude': self.longitude,
            'accuracy': self.accuracy,
            'source': self.source,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class Message(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    message_type = db.Column(db.String(20), default='notification')
    title = db.Column(db.String(200), nullable=False)
    content = db.Column(db.Text)
    sender_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    recipient_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    recipient_type = db.Column(db.String(20), default='user')
    is_read = db.Column(db.Boolean, default=False)
    read_time = db.Column(db.DateTime)
    push_type = db.Column(db.String(20), default='site')
    push_status = db.Column(db.String(20), default='pending')
    push_time = db.Column(db.DateTime)
    related_object_type = db.Column(db.String(50))
    related_object_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    sender = db.relationship('User', foreign_keys=[sender_id], backref='sent_messages')
    recipient = db.relationship('User', foreign_keys=[recipient_id], backref='received_messages')
    
    def to_dict(self):
        return {
            'id': self.id,
            'message_type': self.message_type,
            'title': self.title,
            'content': self.content,
            'sender_id': self.sender_id,
            'recipient_id': self.recipient_id,
            'recipient_type': self.recipient_type,
            'is_read': self.is_read,
            'read_time': self.read_time.isoformat() if self.read_time else None,
            'push_type': self.push_type,
            'push_status': self.push_status,
            'push_time': self.push_time.isoformat() if self.push_time else None,
            'related_object_type': self.related_object_type,
            'related_object_id': self.related_object_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class PendingTask(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    task_type = db.Column(db.String(50), nullable=False)
    title = db.Column(db.String(200), nullable=False)
    description = db.Column(db.Text)
    priority = db.Column(db.Integer, default=3)
    assignee_id = db.Column(db.Integer, db.ForeignKey('user.id'))
    status = db.Column(db.String(20), default='pending')
    due_time = db.Column(db.DateTime)
    completed_time = db.Column(db.DateTime)
    related_object_type = db.Column(db.String(50))
    related_object_id = db.Column(db.Integer)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    assignee = db.relationship('User', backref='pending_tasks')
    
    def to_dict(self):
        return {
            'id': self.id,
            'task_type': self.task_type,
            'title': self.title,
            'description': self.description,
            'priority': self.priority,
            'assignee_id': self.assignee_id,
            'status': self.status,
            'due_time': self.due_time.isoformat() if self.due_time else None,
            'completed_time': self.completed_time.isoformat() if self.completed_time else None,
            'related_object_type': self.related_object_type,
            'related_object_id': self.related_object_id,
            'created_at': self.created_at.isoformat() if self.created_at else None,
        }

class Performance(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(100), nullable=False)
    description = db.Column(db.Text)
    location = db.Column(db.String(100))
    duration = db.Column(db.Integer)
    max_audience = db.Column(db.Integer)
    status = db.Column(db.String(20), default='active')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'name': self.name,
            'description': self.description,
            'location': self.location,
            'duration': self.duration,
            'max_audience': self.max_audience,
            'status': self.status,
        }

class PerformanceSchedule(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    performance_id = db.Column(db.Integer, db.ForeignKey('performance.id'), nullable=False)
    start_time = db.Column(db.DateTime, nullable=False)
    end_time = db.Column(db.DateTime)
    location = db.Column(db.String(100))
    current_audience = db.Column(db.Integer, default=0)
    max_audience = db.Column(db.Integer)
    status = db.Column(db.String(20), default='scheduled')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    performance = db.relationship('Performance', backref='schedules')
    
    def to_dict(self):
        return {
            'id': self.id,
            'performance_id': self.performance_id,
            'start_time': self.start_time.isoformat() if self.start_time else None,
            'end_time': self.end_time.isoformat() if self.end_time else None,
            'location': self.location,
            'current_audience': self.current_audience,
            'max_audience': self.max_audience,
            'status': self.status,
        }
