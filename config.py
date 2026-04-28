import os
from datetime import datetime, timedelta
from typing import Optional

class Config:
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'tourism-scenic-area-secret-key-2024'
    
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///tourism_system.db'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    
    MAIL_SERVER = os.environ.get('MAIL_SERVER') or 'smtp.example.com'
    MAIL_PORT = int(os.environ.get('MAIL_PORT') or 587)
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get('MAIL_USERNAME') or ''
    MAIL_PASSWORD = os.environ.get('MAIL_PASSWORD') or ''
    MAIL_DEFAULT_SENDER = os.environ.get('MAIL_DEFAULT_SENDER') or 'noreply@scenic-area.com'
    
    TOURIST_LEVELS = {
        'regular': {'name': '普通游客', 'priority': 1, 'discount': 1.0},
        'vip': {'name': 'VIP游客', 'priority': 2, 'discount': 0.85},
        'svip': {'name': 'SVIP游客', 'priority': 3, 'discount': 0.7},
    }
    
    TICKET_TYPES = {
        'individual': {'name': '个人票', 'description': '单人单次入园'},
        'group': {'name': '团体票', 'description': '团体票，需旅行社渠道'},
        'annual': {'name': '年票', 'description': '一年内无限次入园'},
        'student': {'name': '学生票', 'description': '学生优惠票，需学生证'},
        'elderly': {'name': '老人票', 'description': '65岁以上老人优惠票'},
    }
    
    MESSAGE_TYPES = {
        'notification': {'name': '通知', 'icon': 'bell'},
        'warning': {'name': '预警', 'icon': 'warning'},
        'reminder': {'name': '提醒', 'icon': 'clock'},
        'system': {'name': '系统', 'icon': 'info'},
    }
    
    PENDING_TASK_TYPES = {
        'guide_audit': {'name': '导游成果审核', 'priority': 1},
        'overdue_ticket': {'name': '过期门票处理', 'priority': 2},
        'reservation_reminder': {'name': '预约提醒', 'priority': 3},
    }
    
    VEHICLE_TYPES = {
        'sightseeing_bus': {'name': '观光巴士', 'capacity': 20, 'price': 20},
        'electric_car': {'name': '电瓶车', 'capacity': 4, 'price': 30},
        'cruise': {'name': '游船', 'capacity': 50, 'price': 50},
        'speedboat': {'name': '快艇', 'capacity': 8, 'price': 80},
    }
    
    RESERVATION_STATUS = {
        'pending': '待确认',
        'confirmed': '已确认',
        'cancelled': '已取消',
        'completed': '已完成',
        'no_show': '未使用',
    }
    
    AUDIT_STATUS = {
        'draft': '草稿',
        'submitted': '待审核',
        'approved': '已通过',
        'rejected': '已拒绝',
    }
    
    @staticmethod
    def get_ticket_type_names():
        return {k: v['name'] for k, v in Config.TICKET_TYPES.items()}
    
    @staticmethod
    def get_vehicle_type_names():
        return {k: v['name'] for k, v in Config.VEHICLE_TYPES.items()}
