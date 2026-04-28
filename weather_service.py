import requests
import json
from datetime import datetime, timedelta
from typing import Dict, Any, Optional, List
from collections import defaultdict
import logging

from models import db, User, Message
from notification_service import MessageService, EmailService
from config import Config

logger = logging.getLogger(__name__)


class WeatherCondition:
    SUNNY = 'sunny'
    CLOUDY = 'cloudy'
    RAINY = 'rainy'
    STORMY = 'stormy'
    SNOWY = 'snowy'
    FOGGY = 'foggy'
    HOT = 'hot'
    COLD = 'cold'
    WINDY = 'windy'


class WeatherAlertLevel:
    NORMAL = 'normal'
    ADVISORY = 'advisory'
    WARNING = 'warning'
    EMERGENCY = 'emergency'


WEATHER_CONDITION_NAMES = {
    WeatherCondition.SUNNY: '晴天',
    WeatherCondition.CLOUDY: '多云',
    WeatherCondition.RAINY: '雨天',
    WeatherCondition.STORMY: '暴雨',
    WeatherCondition.SNOWY: '雪天',
    WeatherCondition.FOGGY: '雾霾',
    WeatherCondition.HOT: '高温',
    WeatherCondition.COLD: '寒冷',
    WeatherCondition.WINDY: '大风',
}


WEATHER_ALERT_MESSAGES = {
    WeatherCondition.SUNNY: {
        'title': '天气提醒：今日晴好',
        'content': '今天天气晴朗，适合户外活动。紫外线较强，请做好防晒措施。',
        'level': WeatherAlertLevel.NORMAL,
    },
    WeatherCondition.CLOUDY: {
        'title': '天气提醒：今日多云',
        'content': '今天多云，气温适宜，适合游玩。',
        'level': WeatherAlertLevel.NORMAL,
    },
    WeatherCondition.RAINY: {
        'title': '天气提醒：今日有雨',
        'content': '今天有降雨，请携带雨具。部分室外景点可能关闭，建议优先选择室内景点。',
        'level': WeatherAlertLevel.ADVISORY,
    },
    WeatherCondition.STORMY: {
        'title': '【重要提醒：暴雨预警',
        'content': '预计今天将有暴雨，请尽量避免户外活动。景区可能临时关闭，请关注景区最新公告。',
        'level': WeatherAlertLevel.WARNING,
    },
    WeatherCondition.SNOWY: {
        'title': '天气提醒：今日降雪',
        'content': '今天有降雪，道路可能湿滑，请小心行走。部分室外景点可能关闭。',
        'level': WeatherAlertLevel.ADVISORY,
    },
    WeatherCondition.FOGGY: {
        'title': '天气提醒：今日有雾',
        'content': '今天有雾，能见度较低，请注意交通安全。',
        'level': WeatherAlertLevel.ADVISORY,
    },
    WeatherCondition.HOT: {
        'title': '高温提醒',
        'content': '今日气温较高，请注意防暑降温，及时补充水分。建议避免中暑。',
        'level': WeatherAlertLevel.ADVISORY,
    },
    WeatherCondition.COLD: {
        'title': '寒冷提醒',
        'content': '今日气温较低，请注意保暖。',
        'level': WeatherAlertLevel.ADVISORY,
    },
    WeatherCondition.WINDY: {
        'title': '大风提醒',
        'content': '今日风力较大，请注意安全。高处和高空项目可能临时关闭。',
        'level': WeatherAlertLevel.ADVISORY,
    },
}


class WeatherService:
    _api_key = None
    _api_base_url = None
    _city = 'Beijing'
    _mock_mode = 'auto'
    _last_weather_data = None
    _last_fetch_time = None
    _cache_duration = timedelta(hours=1)
    
    @classmethod
    def configure(
        cls,
        api_key: Optional[str] = None,
        api_base_url: Optional[str] = None,
        city: str = 'Beijing',
        mode: str = 'auto',
    ):
        cls._api_key = api_key
        cls._api_base_url = api_base_url
        cls._city = city
        cls._mode = mode
    
    @classmethod
    def fetch_weather_data(cls) -> Optional[Dict[str, Any]]:
        if cls._last_weather_data and cls._last_fetch_time:
            if datetime.now() - cls._last_fetch_time < cls._cache_duration:
                return cls._last_weather_data
        
        if cls._mode == 'mock' or not cls._api_key:
            cls._last_weather_data = cls._generate_mock_weather()
        else:
            cls._last_weather_data = cls._fetch_from_api()
        
        cls._last_fetch_time = datetime.now()
        return cls._last_weather_data
    
    @classmethod
    def _fetch_from_api(cls) -> Optional[Dict[str, Any]]:
        if not cls._api_key:
            return cls._generate_mock_weather()
        
        try:
            params = {
                'key': cls._api_key,
                'city': cls._city,
            }
            
            if cls._api_base_url:
                url = f"{cls._api_base_url}/weather/now.json"
            else:
                url = f"https://api.openweathermap.org/data/2.5/weather"
                params = {
                    'q': cls._city,
                    'appid': cls._api_key,
                    'units': 'metric',
                    'lang': 'zh_cn',
                }
            
            response = requests.get(url, params=params, timeout=10)
            response.raise_for_status()
            data = response.json()
            
            return cls._parse_api_response(data)
            
        except Exception as e:
            logger.error(f"Failed to fetch weather from API: {e}")
            return cls._generate_mock_weather()
    
    @classmethod
    def _parse_api_response(cls, data: Dict) -> Dict[str, Any]:
        weather_main = data.get('weather', [{}])[0].get('main', '').lower()
        temp = data.get('main', {}).get('temp', 25)
        humidity = data.get('main', {}).get('humidity', 50)
        wind_speed = data.get('wind', {}).get('speed', 0)
        
        condition = cls._map_weather_condition(weather_main, temp, wind_speed)
        
        return {
            'condition': condition,
            'condition_name': WEATHER_CONDITION_NAMES.get(condition, '未知'),
            'temperature': round(temp, 1),
            'humidity': humidity,
            'wind_speed': wind_speed,
            'description': data.get('weather', [{}])[0].get('description', ''),
            'fetched_at': datetime.now().isoformat(),
            'source': 'api',
        }
    
    @classmethod
    def _map_weather_condition(
        cls,
        weather_main: str,
        temp: float,
        wind_speed: float,
    ) -> str:
        weather_main = weather_main.lower()
        
        if 'rain' in weather_main or 'drizzle' in weather_main:
            return WeatherCondition.RAINY
        elif 'thunderstorm' in weather_main:
            return WeatherCondition.STORMY
        elif 'snow' in weather_main:
            return WeatherCondition.SNOWY
        elif 'fog' in weather_main or 'mist' in weather_main or 'haze' in weather_main:
            return WeatherCondition.FOGGY
        elif 'cloud' in weather_main:
            return WeatherCondition.CLOUDY
        
        if temp > 35:
            return WeatherCondition.HOT
        if temp < 5:
            return WeatherCondition.COLD
        
        if wind_speed > 10:
            return WeatherCondition.WINDY
        
        return WeatherCondition.SUNNY
    
    @classmethod
    def _generate_mock_weather(cls) -> Dict[str, Any]:
        import random
        
        conditions = [
            WeatherCondition.SUNNY,
            WeatherCondition.CLOUDY,
            WeatherCondition.RAINY,
            WeatherCondition.HOT,
        ]
        
        weights = [0.4, 0.3, 0.15, 0.15]
        
        condition = random.choices(conditions, weights=weights)[0]
        
        base_temp = 25
        if condition == WeatherCondition.HOT:
            base_temp = 38
        elif condition == WeatherCondition.RAINY:
            base_temp = 20
        
        temp = base_temp + random.uniform(-2, 2)
        
        return {
            'condition': condition,
            'condition_name': WEATHER_CONDITION_NAMES.get(condition, '未知'),
            'temperature': round(temp, 1),
            'humidity': random.randint(40, 80),
            'wind_speed': round(random.uniform(1, 8), 1),
            'description': cls._get_mock_description(condition),
            'fetched_at': datetime.now().isoformat(),
            'source': 'mock',
        }
    
    @classmethod
    def _get_mock_description(cls, condition: str) -> str:
        descriptions = {
            WeatherCondition.SUNNY: '天气晴朗，阳光明媚',
            WeatherCondition.CLOUDY: '天空多云，气温适宜',
            WeatherCondition.RAINY: '有小到中雨，请带伞',
            WeatherCondition.STORMY: '暴雨天气，请注意安全',
            WeatherCondition.SNOWY: '有降雪天气，注意保暖',
            WeatherCondition.FOGGY: '有雾，能见度较低',
            WeatherCondition.HOT: '高温天气，注意防暑',
            WeatherCondition.COLD: '气温较低，注意保暖',
            WeatherCondition.WINDY: '风力较大，注意安全',
        }
        return descriptions.get(condition, '天气状况一般')
    
    @classmethod
    def analyze_weather_impact(cls, weather_data: Dict[str, Any]) -> Dict[str, Any]:
        condition = weather_data.get('condition', '')
        temp = weather_data.get('temperature', 25)
        
        impacts = {
            'outdoor_activities_recommended': True,
            'affected_routes': [],
            'closed_routes': [],
            'recommendations': [],
            'warning_level': WeatherAlertLevel.NORMAL,
        }
        
        alert_info = WEATHER_ALERT_MESSAGES.get(condition, {})
        impacts['warning_level'] = alert_info.get('level', WeatherAlertLevel.NORMAL)
        
        if condition == WeatherCondition.STORMY:
            impacts['outdoor_activities_recommended'] = False
            impacts['closed_routes'] = ['sightseeing_bus', 'cruise', 'speedboat', 'electric_car']
            impacts['recommendations'].append('建议取消室外活动暂停')
            impacts['recommendations'].append('室内景点推荐：古镇风情区、演艺广场室内演出')
            
        elif condition == WeatherCondition.RAINY:
            impacts['closed_routes'] = ['speedboat']
            impacts['recommendations'].append('建议携带雨具')
            impacts['recommendations'].append('室外观光巴士可能受影响，建议选择室内景点')
            
        elif condition == WeatherCondition.HOT:
            impacts['recommendations'].append('建议选择早晨和傍晚游玩，避开正午高温')
            impacts['recommendations'].append('注意防暑降温，及时补充水分')
            impacts['affected_routes'] = ['sightseeing_bus', 'electric_car']
            
        elif condition == WeatherCondition.COLD:
            impacts['recommendations'].append('注意保暖')
            impacts['affected_routes'] = ['cruise', 'speedboat']
            
        elif condition == WeatherCondition.WINDY:
            impacts['closed_routes'] = ['speedboat']
            impacts['recommendations'].append('高空项目可能关闭')
            
        elif condition == WeatherCondition.FOGGY:
            impacts['affected_routes'] = ['sightseeing_bus', 'speedboat']
            impacts['recommendations'].append('注意交通安全')
            
        elif condition == WeatherCondition.SNOWY:
            impacts['outdoor_activities_recommended'] = False
            impacts['closed_routes'] = ['electric_car', 'speedboat']
            impacts['recommendations'].append('道路湿滑，注意安全')
            
        impacts['recommendations'].append(f'当前气温: {weather_data.get("condition_name", "未知")}')
        impacts['recommendations'].append(f'气温: {weather_data.get("temperature", 0)}°C')
        
        return impacts
    
    @classmethod
    def check_and_send_alerts(cls) -> Dict[str, Any]:
        weather_data = cls.fetch_weather_data()
        if not weather_data:
            return {'success': False, 'message': '无法获取天气数据'}
        
        condition = weather_data.get('condition', '')
        alert_info = WEATHER_ALERT_MESSAGES.get(condition, {})
        
        if not alert_info:
            return {
                'success': True,
                'weather': weather_data,
                'alerts_sent': 0,
                'message': '无需发送天气提醒',
            }
        
        warning_level = alert_info.get('level', WeatherAlertLevel.NORMAL)
        
        if warning_level == WeatherAlertLevel.NORMAL:
            users_to_notify = User.query.filter(
                User.status == 'active',
            ).all()
        else:
            users_to_notify = User.query.filter(
                User.status == 'active',
            ).all()
        
        message_type = 'warning' if warning_level in [WeatherAlertLevel.WARNING, WeatherAlertLevel.EMERGENCY] else 'notification'
        
        alerts_sent = 0
        for user in users_to_notify:
            try:
                MessageService.create_message(
                    recipient_id=user.id,
                    title=alert_info['title'],
                    content=alert_info['content'],
                    message_type=message_type,
                    related_object_type='weather_alert',
                )
                
                if user.email:
                    EmailService.send_email(
                        to_email=user.email,
                        subject=alert_info['title'],
                        body=alert_info['content'],
                    )
                
                alerts_sent += 1
            except Exception as e:
                    logger.error(f"Failed to send weather alert to user {user.id}: {e}")
        
        impacts = cls.analyze_weather_impact(weather_data)
        
        return {
            'success': True,
            'weather': weather_data,
            'warning_level': warning_level,
            'alerts_sent': alerts_sent,
            'impact_analysis': impacts,
        }
    
    @classmethod
    def get_current_weather(cls) -> Dict[str, Any]:
        weather_data = cls.fetch_weather_data()
        if not weather_data:
            return {'success': False, 'message': '无法获取天气数据'}
        
        impacts = cls.analyze_weather_impact(weather_data)
        alert_info = WEATHER_ALERT_MESSAGES.get(weather_data.get('condition', ''), {})
        
        return {
            'success': True,
            'weather': weather_data,
            'warning_level': alert_info.get('level', WeatherAlertLevel.NORMAL),
            'alert_title': alert_info.get('title', ''),
            'alert_content': alert_info.get('content', ''),
            'impact_analysis': impacts,
        }
    
    @classmethod
    def send_custom_weather_alert(
        cls,
        alert_type: str,
        title: str,
        content: str,
        severity: str = 'moderate',
    ) -> int:
        from notification_service import WeatherAlertService
        
        return WeatherAlertService.send_weather_alert(
            alert_type=alert_type,
            title=title,
            content=content,
            severity=severity,
        )
