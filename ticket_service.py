import uuid
import qrcode
import io
import base64
from datetime import datetime, timedelta
from typing import List, Optional, Dict, Any
from sqlalchemy.exc import SQLAlchemyError

from models import (
    db, Ticket, TicketType, TravelAgency, TicketFrozen, User, ScenicSpot
)
from config import Config


class TicketService:
    @staticmethod
    def generate_ticket_no() -> str:
        timestamp = datetime.now().strftime('%Y%m%d%H%M%S')
        random_part = uuid.uuid4().hex[:6].upper()
        return f'T{timestamp}{random_part}'
    
    @staticmethod
    def generate_qr_code(ticket_no: str) -> str:
        qr = qrcode.QRCode(version=1, box_size=10, border=5)
        qr.add_data(ticket_no)
        qr.make(fit=True)
        img = qr.make_image(fill_color='black', back_color='white')
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        qr_code_base64 = base64.b64encode(buffer.getvalue()).decode()
        return f'data:image/png;base64,{qr_code_base64}'
    
    @staticmethod
    def get_ticket_type_by_id(ticket_type_id: int) -> Optional[TicketType]:
        return TicketType.query.get(ticket_type_id)
    
    @staticmethod
    def get_ticket_type_by_code(code: str) -> Optional[TicketType]:
        return TicketType.query.filter_by(code=code).first()
    
    @staticmethod
    def get_all_ticket_types(status: Optional[str] = None) -> List[TicketType]:
        query = TicketType.query
        if status:
            query = query.filter_by(status=status)
        return query.all()
    
    @staticmethod
    def create_ticket_type(
        code: str,
        name: str,
        price: float,
        description: Optional[str] = None,
        original_price: Optional[float] = None,
        valid_days: int = 1,
        is_group_ticket: bool = False,
        min_group_size: int = 10,
    ) -> TicketType:
        if TicketType.query.filter_by(code=code).first():
            raise ValueError(f'门票类型代码 {code} 已存在')
        
        ticket_type = TicketType(
            code=code,
            name=name,
            price=price,
            description=description,
            original_price=original_price or price,
            valid_days=valid_days,
            is_group_ticket=is_group_ticket,
            min_group_size=min_group_size,
            status='active',
        )
        db.session.add(ticket_type)
        db.session.commit()
        return ticket_type


class AgencyCreditService:
    @staticmethod
    def get_agency_by_id(agency_id: int) -> Optional[TravelAgency]:
        return TravelAgency.query.get(agency_id)
    
    @staticmethod
    def get_all_agencies(status: Optional[str] = None) -> List[TravelAgency]:
        query = TravelAgency.query
        if status:
            query = query.filter_by(status=status)
        return query.all()
    
    @staticmethod
    def create_agency(
        name: str,
        license_no: str,
        contact_person: Optional[str] = None,
        contact_phone: Optional[str] = None,
        email: Optional[str] = None,
        address: Optional[str] = None,
        credit_limit: float = 100000.0,
    ) -> TravelAgency:
        if TravelAgency.query.filter_by(license_no=license_no).first():
            raise ValueError(f'旅行社执照号 {license_no} 已存在')
        
        agency = TravelAgency(
            name=name,
            license_no=license_no,
            contact_person=contact_person,
            contact_phone=contact_phone,
            email=email,
            address=address,
            credit_limit=credit_limit,
            used_credit=0,
            status='active',
        )
        db.session.add(agency)
        db.session.commit()
        return agency
    
    @staticmethod
    def update_credit_limit(agency_id: int, new_limit: float) -> TravelAgency:
        agency = TravelAgency.query.get(agency_id)
        if not agency:
            raise ValueError(f'旅行社 ID {agency_id} 不存在')
        
        if new_limit < agency.used_credit:
            raise ValueError('新的信用额度不能小于已使用额度')
        
        agency.credit_limit = new_limit
        db.session.commit()
        return agency
    
    @staticmethod
    def check_credit_available(agency_id: int, amount: float) -> bool:
        agency = TravelAgency.query.get(agency_id)
        if not agency:
            return False
        return (agency.credit_limit - agency.used_credit) >= amount


class TicketFrozenService:
    @staticmethod
    def get_frozen_record_by_id(frozen_id: int) -> Optional[TicketFrozen]:
        return TicketFrozen.query.get(frozen_id)
    
    @staticmethod
    def get_agency_frozen_records(
        agency_id: int,
        status: Optional[str] = None,
    ) -> List[TicketFrozen]:
        query = TicketFrozen.query.filter_by(agency_id=agency_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(TicketFrozen.created_at.desc()).all()
    
    @staticmethod
    def get_ticket_type_frozen_records(
        agency_id: int,
        ticket_type_id: int,
        valid_date: Optional[datetime] = None,
    ) -> List[TicketFrozen]:
        if valid_date is None:
            valid_date = datetime.utcnow()
        
        return TicketFrozen.query.filter(
            TicketFrozen.agency_id == agency_id,
            TicketFrozen.ticket_type_id == ticket_type_id,
            TicketFrozen.valid_from <= valid_date,
            TicketFrozen.valid_to >= valid_date,
            TicketFrozen.status == 'active',
        ).all()
    
    @staticmethod
    def get_available_quantity(
        agency_id: int,
        ticket_type_id: int,
        valid_date: Optional[datetime] = None,
    ) -> int:
        frozen_records = TicketFrozenService.get_ticket_type_frozen_records(
            agency_id, ticket_type_id, valid_date
        )
        total_available = 0
        for record in frozen_records:
            total_available += (record.quantity - record.used_quantity)
        return total_available
    
    @staticmethod
    def freeze_tickets(
        agency_id: int,
        ticket_type_id: int,
        quantity: int,
        valid_from: datetime,
        valid_to: datetime,
    ) -> TicketFrozen:
        agency = TravelAgency.query.get(agency_id)
        if not agency or agency.status != 'active':
            raise ValueError('旅行社不存在或状态无效')
        
        ticket_type = TicketType.query.get(ticket_type_id)
        if not ticket_type or ticket_type.status != 'active':
            raise ValueError('门票类型不存在或状态无效')
        
        total_amount = ticket_type.price * quantity
        if not AgencyCreditService.check_credit_available(agency_id, total_amount):
            raise ValueError('旅行社信用额度不足，无法冻结门票')
        
        agency.used_credit += total_amount
        
        frozen_record = TicketFrozen(
            agency_id=agency_id,
            ticket_type_id=ticket_type_id,
            quantity=quantity,
            frozen_quantity=quantity,
            used_quantity=0,
            valid_from=valid_from,
            valid_to=valid_to,
            status='active',
        )
        db.session.add(frozen_record)
        db.session.commit()
        
        return frozen_record
    
    @staticmethod
    def consume_frozen_tickets(
        agency_id: int,
        ticket_type_id: int,
        quantity: int,
        valid_date: Optional[datetime] = None,
    ) -> bool:
        if valid_date is None:
            valid_date = datetime.utcnow()
        
        available = TicketFrozenService.get_available_quantity(
            agency_id, ticket_type_id, valid_date
        )
        if available < quantity:
            raise ValueError(f'可用额度不足，当前可用: {available}, 需求: {quantity}')
        
        frozen_records = TicketFrozenService.get_ticket_type_frozen_records(
            agency_id, ticket_type_id, valid_date
        )
        
        remaining = quantity
        for record in frozen_records:
            if remaining <= 0:
                break
            record_available = record.quantity - record.used_quantity
            if record_available > 0:
                consume = min(remaining, record_available)
                record.used_quantity += consume
                remaining -= consume
        
        db.session.commit()
        return True
    
    @staticmethod
    def release_frozen_tickets(frozen_id: int) -> bool:
        frozen_record = TicketFrozen.query.get(frozen_id)
        if not frozen_record:
            raise ValueError('冻结记录不存在')
        
        if frozen_record.status != 'active':
            raise ValueError('冻结记录状态无效')
        
        ticket_type = frozen_record.ticket_type
        agency = frozen_record.agency
        
        unused_quantity = frozen_record.quantity - frozen_record.used_quantity
        refund_amount = ticket_type.price * unused_quantity
        
        agency.used_credit -= refund_amount
        frozen_record.status = 'released'
        
        db.session.commit()
        return True


class TicketIssuanceService:
    @staticmethod
    def get_ticket_by_id(ticket_id: int) -> Optional[Ticket]:
        return Ticket.query.get(ticket_id)
    
    @staticmethod
    def get_ticket_by_no(ticket_no: str) -> Optional[Ticket]:
        return Ticket.query.filter_by(ticket_no=ticket_no).first()
    
    @staticmethod
    def get_user_tickets(user_id: int, status: Optional[str] = None) -> List[Ticket]:
        query = Ticket.query.filter_by(booker_id=user_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(Ticket.created_at.desc()).all()
    
    @staticmethod
    def get_agency_tickets(agency_id: int, status: Optional[str] = None) -> List[Ticket]:
        query = Ticket.query.filter_by(agency_id=agency_id)
        if status:
            query = query.filter_by(status=status)
        return query.order_by(Ticket.created_at.desc()).all()
    
    @staticmethod
    def issue_individual_ticket(
        ticket_type_id: int,
        tourist_name: str,
        tourist_id_card: str,
        tourist_phone: Optional[str] = None,
        booker_id: Optional[int] = None,
        valid_days: Optional[int] = None,
    ) -> Ticket:
        ticket_type = TicketType.query.get(ticket_type_id)
        if not ticket_type or ticket_type.status != 'active':
            raise ValueError('门票类型不存在或状态无效')
        
        if ticket_type.is_group_ticket:
            raise ValueError('团体票不能作为个人票发售')
        
        user = None
        discount = 1.0
        if booker_id:
            user = User.query.get(booker_id)
            if user and user.level in Config.TOURIST_LEVELS:
                discount = Config.TOURIST_LEVELS[user.level]['discount']
        
        actual_price = ticket_type.price * discount
        days = valid_days or ticket_type.valid_days
        valid_from = datetime.utcnow()
        valid_to = valid_from + timedelta(days=days)
        
        ticket_no = TicketService.generate_ticket_no()
        qr_code = TicketService.generate_qr_code(ticket_no)
        
        ticket = Ticket(
            ticket_no=ticket_no,
            ticket_type_id=ticket_type_id,
            tourist_name=tourist_name,
            tourist_id_card=tourist_id_card,
            tourist_phone=tourist_phone,
            price=ticket_type.price,
            discount=discount,
            actual_price=actual_price,
            booker_id=booker_id,
            status='valid',
            valid_from=valid_from,
            valid_to=valid_to,
            qr_code=qr_code,
        )
        db.session.add(ticket)
        db.session.commit()
        
        return ticket
    
    @staticmethod
    def issue_group_ticket(
        agency_id: int,
        ticket_type_id: int,
        quantity: int,
        tourist_names: List[str],
        booker_id: Optional[int] = None,
        valid_from: Optional[datetime] = None,
    ) -> List[Ticket]:
        agency = TravelAgency.query.get(agency_id)
        if not agency or agency.status != 'active':
            raise ValueError('旅行社不存在或状态无效')
        
        ticket_type = TicketType.query.get(ticket_type_id)
        if not ticket_type or ticket_type.status != 'active':
            raise ValueError('门票类型不存在或状态无效')
        
        if not ticket_type.is_group_ticket:
            raise ValueError('此门票类型不是团体票')
        
        if quantity < ticket_type.min_group_size:
            raise ValueError(f'团体票最少需要 {ticket_type.min_group_size} 人')
        
        if len(tourist_names) != quantity:
            raise ValueError('游客姓名列表长度与购票数量不匹配')
        
        available = TicketFrozenService.get_available_quantity(
            agency_id, ticket_type_id, valid_from
        )
        if available < quantity:
            raise ValueError(f'旅行社可用额度不足，当前可用: {available}, 需求: {quantity}')
        
        check_date = valid_from or datetime.utcnow()
        TicketFrozenService.consume_frozen_tickets(
            agency_id, ticket_type_id, quantity, check_date
        )
        
        tickets = []
        for tourist_name in tourist_names:
            ticket_no = TicketService.generate_ticket_no()
            qr_code = TicketService.generate_qr_code(ticket_no)
            
            days = ticket_type.valid_days
            start_date = valid_from or datetime.utcnow()
            valid_to = start_date + timedelta(days=days)
            
            ticket = Ticket(
                ticket_no=ticket_no,
                ticket_type_id=ticket_type_id,
                tourist_name=tourist_name,
                price=ticket_type.price,
                discount=1.0,
                actual_price=ticket_type.price,
                agency_id=agency_id,
                booker_id=booker_id,
                status='valid',
                valid_from=start_date,
                valid_to=valid_to,
                qr_code=qr_code,
            )
            db.session.add(ticket)
            tickets.append(ticket)
        
        db.session.commit()
        
        return tickets
    
    @staticmethod
    def check_ticket_valid(ticket_no: str) -> Dict[str, Any]:
        ticket = Ticket.query.filter_by(ticket_no=ticket_no).first()
        if not ticket:
            return {'valid': False, 'reason': '门票不存在'}
        
        now = datetime.utcnow()
        
        if ticket.status != 'valid':
            if ticket.status == 'used':
                return {'valid': False, 'reason': '门票已使用'}
            elif ticket.status == 'expired':
                return {'valid': False, 'reason': '门票已过期'}
            elif ticket.status == 'cancelled':
                return {'valid': False, 'reason': '门票已取消'}
            else:
                return {'valid': False, 'reason': '门票状态无效'}
        
        if ticket.valid_from and now < ticket.valid_from:
            return {'valid': False, 'reason': '门票尚未生效'}
        
        if ticket.valid_to and now > ticket.valid_to:
            ticket.status = 'expired'
            db.session.commit()
            return {'valid': False, 'reason': '门票已过期'}
        
        return {
            'valid': True,
            'ticket': ticket.to_dict(),
        }
    
    @staticmethod
    def checkin_ticket(ticket_no: str) -> Dict[str, Any]:
        ticket = Ticket.query.filter_by(ticket_no=ticket_no).first()
        if not ticket:
            return {'success': False, 'reason': '门票不存在'}
        
        check_result = TicketIssuanceService.check_ticket_valid(ticket_no)
        if not check_result['valid']:
            return {'success': False, 'reason': check_result['reason']}
        
        ticket.status = 'used'
        ticket.checkin_time = datetime.utcnow()
        
        db.session.commit()
        
        return {
            'success': True,
            'ticket': ticket.to_dict(),
        }
    
    @staticmethod
    def cancel_ticket(ticket_id: int) -> bool:
        ticket = Ticket.query.get(ticket_id)
        if not ticket:
            raise ValueError('门票不存在')
        
        if ticket.status != 'valid':
            raise ValueError('只有有效门票可以取消')
        
        if ticket.agency_id and ticket.ticket_type.is_group_ticket:
            ticket_type = ticket.ticket_type
            agency = ticket.agency
            agency.used_credit -= ticket.actual_price
            frozen_records = TicketFrozenService.get_ticket_type_frozen_records(
                ticket.agency_id, ticket.ticket_type_id, datetime.utcnow()
            )
            if frozen_records:
                frozen_records[0].used_quantity -= 1
        
        ticket.status = 'cancelled'
        db.session.commit()
        
        return True
