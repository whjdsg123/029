from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
from collections import defaultdict
import logging

from models import db, TravelAgency, TicketType, TicketFrozen, Ticket
from ticket_service import TicketFrozenService, AgencyCreditService
from config import Config

logger = logging.getLogger(__name__)


class AutoFreezeConfig:
    DEFAULT_WEEKLY_TICKETS = {
        'group': 200,
        'group_student': 100,
    }
    
    DEFAULT_FREEZE_DAYS = 7
    
    AGENCY_SPECIFIC_QUOTAS = {}
    
    AUTO_FREEZE_ENABLED = True


class AutoFreezeService:
    _config = AutoFreezeConfig()
    
    @classmethod
    def configure(
        cls,
        default_weekly_tickets: Optional[Dict[str, int]] = None,
        agency_quotas: Optional[Dict[int, Dict[str, int]]] = None,
        freeze_days: int = 7,
        enabled: bool = True,
    ):
        if default_weekly_tickets:
            cls._config.DEFAULT_WEEKLY_TICKETS = default_weekly_tickets
        if agency_quotas:
            cls._config.AGENCY_SPECIFIC_QUOTAS = agency_quotas
        cls._config.DEFAULT_FREEZE_DAYS = freeze_days
        cls._config.AUTO_FREEZE_ENABLED = enabled
    
    @classmethod
    def get_agency_quota(cls, agency_id: int, ticket_type_code: str) -> int:
        if agency_id in cls._config.AGENCY_SPECIFIC_QUOTAS:
            agency_quotas = cls._config.AGENCY_SPECIFIC_QUOTAS[agency_id]
            if ticket_type_code in agency_quotas:
                return agency_quotas[ticket_type_code]
        
        return cls._config.DEFAULT_WEEKLY_TICKETS.get(ticket_type_code, 50)
    
    @classmethod
    def calculate_usage_based_quota(
        cls,
        agency_id: int,
        ticket_type_id: int,
        lookback_weeks: int = 4,
    ) -> int:
        now = datetime.utcnow()
        start_time = now - timedelta(weeks=lookback_weeks)
        
        used_tickets = Ticket.query.filter(
            Ticket.agency_id == agency_id,
            Ticket.ticket_type_id == ticket_type_id,
            Ticket.created_at >= start_time,
        ).count()
        
        if used_tickets == 0:
            return cls.get_agency_quota(agency_id, 'group')
        
        weekly_average = used_tickets / lookback_weeks
        
        buffer_multiplier = 1.3
        calculated_quota = int(weekly_average * buffer_multiplier)
        
        min_quota = 20
        max_quota = 1000
        
        return max(min_quota, min(calculated_quota, max_quota))
    
    @classmethod
    def check_existing_freeze(
        cls,
        agency_id: int,
        ticket_type_id: int,
        valid_from: datetime,
        valid_to: datetime,
    ) -> Optional[TicketFrozen]:
        return TicketFrozen.query.filter(
            TicketFrozen.agency_id == agency_id,
            TicketFrozen.ticket_type_id == ticket_type_id,
            TicketFrozen.valid_from <= valid_to,
            TicketFrozen.valid_to >= valid_from,
            TicketFrozen.status == 'active',
        ).first()
    
    @classmethod
    def auto_freeze_for_next_week(
        cls,
        agency_ids: Optional[List[int]] = None,
        use_usage_based: bool = True,
    ) -> Dict[str, Any]:
        if not cls._config.AUTO_FREEZE_ENABLED:
            return {
                'success': True,
                'message': '自动冻结功能已禁用',
                'freezes_created': 0,
                'agencies_processed': 0,
                'total_tickets_frozen': 0,
            }
        
        now = datetime.utcnow()
        
        next_monday = now + timedelta(days=(7 - now.weekday()))
        valid_from = next_monday.replace(hour=0, minute=0, second=0, microsecond=0)
        valid_to = valid_from + timedelta(days=6, hours=23, minutes=59, seconds=59)
        
        if agency_ids:
            agencies = TravelAgency.query.filter(
                TravelAgency.id.in_(agency_ids),
                TravelAgency.status == 'active',
            ).all()
        else:
            agencies = TravelAgency.query.filter_by(status='active').all()
        
        group_ticket_types = TicketType.query.filter_by(
            is_group_ticket=True,
            status='active',
        ).all()
        
        results = {
            'freezes_created': 0,
            'agencies_processed': 0,
            'total_tickets_frozen': 0,
            'skipped': [],
            'errors': [],
        }
        
        for agency in agencies:
            results['agencies_processed'] += 1
            
            for ticket_type in group_ticket_types:
                try:
                    existing = cls.check_existing_freeze(
                        agency.id,
                        ticket_type.id,
                        valid_from,
                        valid_to,
                    )
                    
                    if existing:
                        results['skipped'].append({
                            'agency_id': agency.id,
                            'agency_name': agency.name,
                            'ticket_type_id': ticket_type.id,
                            'ticket_type_name': ticket_type.name,
                            'reason': '已存在有效冻结记录',
                        })
                        continue
                    
                    if use_usage_based:
                        quota = cls.calculate_usage_based_quota(
                            agency.id,
                            ticket_type.id,
                            lookback_weeks=4,
                        )
                    else:
                        quota = cls.get_agency_quota(agency.id, ticket_type.code)
                    
                    if quota <= 0:
                        results['skipped'].append({
                            'agency_id': agency.id,
                            'agency_name': agency.name,
                            'ticket_type_id': ticket_type.id,
                            'ticket_type_name': ticket_type.name,
                            'reason': '配额为0',
                        })
                        continue
                    
                    total_amount = ticket_type.price * quota
                    available_credit = agency.credit_limit - agency.used_credit
                    
                    if available_credit < total_amount:
                        if available_credit <= 0:
                            results['skipped'].append({
                                'agency_id': agency.id,
                                'agency_name': agency.name,
                                'ticket_type_id': ticket_type.id,
                                'ticket_type_name': ticket_type.name,
                                'reason': '信用额度不足',
                            })
                            continue
                        else:
                            adjusted_quota = int(available_credit / ticket_type.price)
                            if adjusted_quota > 0:
                                quota = adjusted_quota
                                logger.info(f"调整配额: {agency.name} - {ticket_type.name}: {quota}")
                            else:
                                results['skipped'].append({
                                    'agency_id': agency.id,
                                    'agency_name': agency.name,
                                    'ticket_type_id': ticket_type.id,
                                    'ticket_type_name': ticket_type.name,
                                    'reason': '信用额度不足以冻结至少1张票',
                                })
                                continue
                    
                    frozen_record = TicketFrozenService.freeze_tickets(
                        agency_id=agency.id,
                        ticket_type_id=ticket_type.id,
                        quantity=quota,
                        valid_from=valid_from,
                        valid_to=valid_to,
                    )
                    
                    results['freezes_created'] += 1
                    results['total_tickets_frozen'] += quota
                    
                except Exception as e:
                    error_msg = str(e)
                    results['errors'].append({
                        'agency_id': agency.id,
                        'agency_name': agency.name,
                        'ticket_type_id': ticket_type.id,
                        'ticket_type_name': ticket_type.name,
                        'error': error_msg,
                    })
                    logger.error(f"自动冻结失败: {agency.name} - {ticket_type.name}: {error_msg}")
        
        results['valid_from'] = valid_from.isoformat()
        results['valid_to'] = valid_to.isoformat()
        
        return results
    
    @classmethod
    def auto_freeze_for_agency(
        cls,
        agency_id: int,
        valid_from: Optional[datetime] = None,
        valid_to: Optional[datetime] = None,
        use_usage_based: bool = True,
        custom_quotas: Optional[Dict[int, int]] = None,
    ) -> Dict[str, Any]:
        agency = TravelAgency.query.get(agency_id)
        if not agency or agency.status != 'active':
            return {
                'success': False,
                'message': '旅行社不存在或状态无效',
            }
        
        now = datetime.utcnow()
        if valid_from is None:
            valid_from = now.replace(hour=0, minute=0, second=0, microsecond=0)
        if valid_to is None:
            valid_to = valid_from + timedelta(days=cls._config.DEFAULT_FREEZE_DAYS)
        
        group_ticket_types = TicketType.query.filter_by(
            is_group_ticket=True,
            status='active',
        ).all()
        
        results = {
            'success': True,
            'agency_id': agency_id,
            'agency_name': agency.name,
            'freezes_created': 0,
            'total_tickets_frozen': 0,
            'details': [],
            'valid_from': valid_from.isoformat(),
            'valid_to': valid_to.isoformat(),
        }
        
        for ticket_type in group_ticket_types:
            try:
                existing = cls.check_existing_freeze(
                    agency_id,
                    ticket_type.id,
                    valid_from,
                    valid_to,
                )
                
                if existing:
                    results['details'].append({
                        'ticket_type_id': ticket_type.id,
                        'ticket_type_name': ticket_type.name,
                        'status': 'skipped',
                        'reason': '已存在有效冻结记录',
                    })
                    continue
                
                if custom_quotas and ticket_type.id in custom_quotas:
                    quota = custom_quotas[ticket_type.id]
                elif use_usage_based:
                    quota = cls.calculate_usage_based_quota(agency_id, ticket_type.id)
                else:
                    quota = cls.get_agency_quota(agency_id, ticket_type.code)
                
                if quota <= 0:
                    results['details'].append({
                        'ticket_type_id': ticket_type.id,
                        'ticket_type_name': ticket_type.name,
                        'status': 'skipped',
                        'reason': '配额为0',
                    })
                    continue
                
                frozen_record = TicketFrozenService.freeze_tickets(
                    agency_id=agency_id,
                    ticket_type_id=ticket_type.id,
                    quantity=quota,
                    valid_from=valid_from,
                    valid_to=valid_to,
                )
                
                results['freezes_created'] += 1
                results['total_tickets_frozen'] += quota
                results['details'].append({
                    'ticket_type_id': ticket_type.id,
                    'ticket_type_name': ticket_type.name,
                    'status': 'success',
                    'quantity': quota,
                    'frozen_record_id': frozen_record.id,
                })
                
            except Exception as e:
                results['details'].append({
                    'ticket_type_id': ticket_type.id,
                    'ticket_type_name': ticket_type.name,
                    'status': 'error',
                    'error': str(e),
                })
        
        return results
    
    @classmethod
    def get_auto_freeze_statistics(
        cls,
        agency_id: Optional[int] = None,
    ) -> Dict[str, Any]:
        query = TicketFrozen.query
        
        if agency_id:
            query = query.filter_by(agency_id=agency_id)
        
        total_records = query.count()
        active_records = query.filter_by(status='active').count()
        
        ticket_stats = db.session.query(
            db.func.sum(TicketFrozen.quantity).label('total_frozen'),
            db.func.sum(TicketFrozen.used_quantity).label('total_used'),
        ).filter(
            TicketFrozen.status == 'active'
        ).first()
        
        agency_stats = []
        if not agency_id:
            agency_query = db.session.query(
                TravelAgency.id,
                TravelAgency.name,
                db.func.sum(TicketFrozen.quantity).label('total_frozen'),
                db.func.sum(TicketFrozen.used_quantity).label('total_used'),
            ).join(
                TicketFrozen,
                TravelAgency.id == TicketFrozen.agency_id
            ).filter(
                TicketFrozen.status == 'active'
            ).group_by(
                TravelAgency.id,
                TravelAgency.name
            ).all()
            
            for row in agency_query:
                agency_stats.append({
                    'agency_id': row.id,
                    'agency_name': row.name,
                    'total_frozen': row.total_frozen or 0,
                    'total_used': row.total_used or 0,
                    'remaining': (row.total_frozen or 0) - (row.total_used or 0),
                })
        
        return {
            'success': True,
            'auto_freeze_enabled': cls._config.AUTO_FREEZE_ENABLED,
            'total_records': total_records,
            'active_records': active_records,
            'total_frozen_tickets': ticket_stats.total_frozen or 0,
            'total_used_tickets': ticket_stats.total_used or 0,
            'remaining_tickets': (ticket_stats.total_frozen or 0) - (ticket_stats.total_used or 0),
            'agency_statistics': agency_stats if agency_stats else None,
        }
