from datetime import datetime, timedelta
from app import app, db
from models import (
    User, TravelAgency, ScenicSpot, TicketType, Vehicle, VehicleRoute,
    Performance, PerformanceSchedule, Guide
)
from config import Config


def create_admin_user():
    admin = User.query.filter_by(username='admin').first()
    if not admin:
        admin = User(
            username='admin',
            email='admin@scenic-area.com',
            phone='13800000000',
            real_name='系统管理员',
            user_type='admin',
            level='svip',
            status='active',
        )
        admin.set_password('admin123')
        db.session.add(admin)
        db.session.commit()
        print('管理员用户已创建: admin / admin123')
    else:
        print('管理员用户已存在')
    return admin


def create_manager_user():
    manager = User.query.filter_by(username='manager').first()
    if not manager:
        manager = User(
            username='manager',
            email='manager@scenic-area.com',
            phone='13800000001',
            real_name='景区经理',
            user_type='manager',
            level='vip',
            status='active',
        )
        manager.set_password('manager123')
        db.session.add(manager)
        db.session.commit()
        print('经理用户已创建: manager / manager123')
    else:
        print('经理用户已存在')
    return manager


def create_test_tourist():
    tourist = User.query.filter_by(username='tourist').first()
    if not tourist:
        tourist = User(
            username='tourist',
            email='tourist@example.com',
            phone='13800000002',
            real_name='测试游客',
            id_card='110101199001011234',
            user_type='tourist',
            level='regular',
            status='active',
        )
        tourist.set_password('tourist123')
        db.session.add(tourist)
        db.session.commit()
        print('测试游客已创建: tourist / tourist123')
    else:
        print('测试游客已存在')
    return tourist


def create_travel_agencies():
    agencies = [
        {
            'name': '阳光旅行社',
            'license_no': 'TRAVEL-001',
            'contact_person': '张经理',
            'contact_phone': '13900000001',
            'email': 'contact@sunshine-travel.com',
            'address': '北京市朝阳区旅游大厦101室',
            'credit_limit': 500000.0,
        },
        {
            'name': '快乐假期旅行社',
            'license_no': 'TRAVEL-002',
            'contact_person': '李经理',
            'contact_phone': '13900000002',
            'email': 'contact@happy-holiday.com',
            'address': '上海市浦东新区旅游中心202室',
            'credit_limit': 300000.0,
        },
        {
            'name': '环球旅游集团',
            'license_no': 'TRAVEL-003',
            'contact_person': '王经理',
            'contact_phone': '13900000003',
            'email': 'contact@global-travel.com',
            'address': '广州市天河区环球大厦303室',
            'credit_limit': 800000.0,
        },
    ]
    
    created_count = 0
    for agency_data in agencies:
        existing = TravelAgency.query.filter_by(license_no=agency_data['license_no']).first()
        if not existing:
            agency = TravelAgency(**agency_data, used_credit=0, status='active')
            db.session.add(agency)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 个旅行社')
    else:
        print('旅行社数据已存在')


def create_scenic_spots():
    spots = [
        {
            'name': '主入口广场',
            'description': '景区主入口，游客集散中心，设有售票处、咨询服务台',
            'latitude': 39.9042,
            'longitude': 116.4074,
            'area': 5000.0,
            'max_capacity': 2000,
        },
        {
            'name': '山水画卷区',
            'description': '以自然山水为主题的核心景区，包含瀑布、湖泊、森林步道',
            'latitude': 39.9050,
            'longitude': 116.4080,
            'area': 15000.0,
            'max_capacity': 5000,
        },
        {
            'name': '古镇风情区',
            'description': '仿古建筑群，展示传统文化和民俗风情',
            'latitude': 39.9060,
            'longitude': 116.4090,
            'area': 8000.0,
            'max_capacity': 3000,
        },
        {
            'name': '儿童欢乐园',
            'description': '专为儿童设计的游乐区域，包含多种游乐设施',
            'latitude': 39.9035,
            'longitude': 116.4060,
            'area': 6000.0,
            'max_capacity': 1500,
        },
        {
            'name': '山顶观景台',
            'description': '景区最高点，可俯瞰整个景区美景',
            'latitude': 39.9070,
            'longitude': 116.4100,
            'area': 2000.0,
            'max_capacity': 500,
        },
        {
            'name': '演艺广场',
            'description': '大型室外演艺场地，定期举办文化演出',
            'latitude': 39.9045,
            'longitude': 116.4085,
            'area': 10000.0,
            'max_capacity': 8000,
        },
    ]
    
    created_count = 0
    for spot_data in spots:
        existing = ScenicSpot.query.filter_by(name=spot_data['name']).first()
        if not existing:
            spot = ScenicSpot(**spot_data, current_visitors=0, status='open')
            db.session.add(spot)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 个景点')
    else:
        print('景点数据已存在')


def create_ticket_types():
    ticket_types = [
        {
            'code': 'ADULT-001',
            'name': '成人票',
            'description': '成人单次入园票，18-64岁适用',
            'price': 120.0,
            'original_price': 150.0,
            'valid_days': 1,
            'is_group_ticket': False,
        },
        {
            'code': 'STUDENT-001',
            'name': '学生票',
            'description': '全日制在校学生优惠票，需出示学生证',
            'price': 60.0,
            'original_price': 120.0,
            'valid_days': 1,
            'is_group_ticket': False,
        },
        {
            'code': 'ELDERLY-001',
            'name': '老人票',
            'description': '65岁以上老人优惠票，需出示身份证',
            'price': 60.0,
            'original_price': 120.0,
            'valid_days': 1,
            'is_group_ticket': False,
        },
        {
            'code': 'ANNUAL-001',
            'name': '年卡',
            'description': '一年内无限次入园年卡',
            'price': 999.0,
            'original_price': 1200.0,
            'valid_days': 365,
            'is_group_ticket': False,
        },
        {
            'code': 'GROUP-001',
            'name': '团体成人票',
            'description': '旅行社团体票，10人以上可购',
            'price': 100.0,
            'original_price': 120.0,
            'valid_days': 1,
            'is_group_ticket': True,
            'min_group_size': 10,
        },
        {
            'code': 'GROUP-STU-001',
            'name': '团体学生票',
            'description': '学生团体票，需学校介绍信',
            'price': 50.0,
            'original_price': 60.0,
            'valid_days': 1,
            'is_group_ticket': True,
            'min_group_size': 20,
        },
    ]
    
    created_count = 0
    for tt_data in ticket_types:
        existing = TicketType.query.filter_by(code=tt_data['code']).first()
        if not existing:
            tt = TicketType(**tt_data, status='active')
            db.session.add(tt)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 种门票类型')
    else:
        print('门票类型数据已存在')


def create_vehicles():
    vehicles = [
        {'vehicle_type': 'sightseeing_bus', 'name': '观光巴士-01', 'capacity': 20, 'vehicle_no': 'SB-001'},
        {'vehicle_type': 'sightseeing_bus', 'name': '观光巴士-02', 'capacity': 20, 'vehicle_no': 'SB-002'},
        {'vehicle_type': 'sightseeing_bus', 'name': '观光巴士-03', 'capacity': 20, 'vehicle_no': 'SB-003'},
        {'vehicle_type': 'electric_car', 'name': '电瓶车-01', 'capacity': 4, 'vehicle_no': 'EC-001'},
        {'vehicle_type': 'electric_car', 'name': '电瓶车-02', 'capacity': 4, 'vehicle_no': 'EC-002'},
        {'vehicle_type': 'electric_car', 'name': '电瓶车-03', 'capacity': 4, 'vehicle_no': 'EC-003'},
        {'vehicle_type': 'electric_car', 'name': '电瓶车-04', 'capacity': 4, 'vehicle_no': 'EC-004'},
        {'vehicle_type': 'cruise', 'name': '画舫游船-01', 'capacity': 50, 'vehicle_no': 'CR-001'},
        {'vehicle_type': 'cruise', 'name': '画舫游船-02', 'capacity': 50, 'vehicle_no': 'CR-002'},
        {'vehicle_type': 'speedboat', 'name': '快艇-01', 'capacity': 8, 'vehicle_no': 'SP-001'},
        {'vehicle_type': 'speedboat', 'name': '快艇-02', 'capacity': 8, 'vehicle_no': 'SP-002'},
    ]
    
    created_count = 0
    for v_data in vehicles:
        existing = Vehicle.query.filter_by(vehicle_no=v_data['vehicle_no']).first()
        if not existing:
            v = Vehicle(**v_data, current_status='available', status='active')
            db.session.add(v)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 辆车/船')
    else:
        print('车辆数据已存在')


def create_vehicle_routes():
    spots = ScenicSpot.query.all()
    spot_map = {s.name: s.id for s in spots}
    
    routes = [
        {
            'route_name': '巴士1号线（全景路线）',
            'vehicle_type': 'sightseeing_bus',
            'start_spot_name': '主入口广场',
            'end_spot_name': '山顶观景台',
            'stops': '主入口广场 → 山水画卷区 → 古镇风情区 → 山顶观景台',
            'distance': 5.2,
            'estimated_time': 45,
            'price': 20.0,
        },
        {
            'route_name': '巴士2号线（亲子路线）',
            'vehicle_type': 'sightseeing_bus',
            'start_spot_name': '主入口广场',
            'end_spot_name': '儿童欢乐园',
            'stops': '主入口广场 → 山水画卷区 → 儿童欢乐园',
            'distance': 3.5,
            'estimated_time': 30,
            'price': 15.0,
        },
        {
            'route_name': '电瓶专车（定制路线）',
            'vehicle_type': 'electric_car',
            'start_spot_name': '主入口广场',
            'end_spot_name': '山顶观景台',
            'stops': '可根据需求定制路线',
            'distance': 5.0,
            'estimated_time': 20,
            'price': 30.0,
        },
        {
            'route_name': '画舫环湖游',
            'vehicle_type': 'cruise',
            'start_spot_name': '山水画卷区',
            'end_spot_name': '山水画卷区',
            'stops': '环湖一周，途经山水画卷区多个景点',
            'distance': 3.0,
            'estimated_time': 60,
            'price': 50.0,
        },
        {
            'route_name': '快艇体验游',
            'vehicle_type': 'speedboat',
            'start_spot_name': '山水画卷区',
            'end_spot_name': '山水画卷区',
            'stops': '快速环湖，刺激体验',
            'distance': 5.0,
            'estimated_time': 15,
            'price': 80.0,
        },
    ]
    
    created_count = 0
    for r_data in routes:
        import uuid
        route_code = f'R{r_data["vehicle_type"][:2].upper()}{datetime.now().strftime("%Y%m%d")}{uuid.uuid4().hex[:4].upper()}'
        
        existing = VehicleRoute.query.filter_by(route_name=r_data['route_name']).first()
        if not existing:
            route = VehicleRoute(
                route_code=route_code,
                route_name=r_data['route_name'],
                vehicle_type=r_data['vehicle_type'],
                start_spot_id=spot_map.get(r_data['start_spot_name']),
                end_spot_id=spot_map.get(r_data['end_spot_name']),
                stops=r_data['stops'],
                distance=r_data['distance'],
                estimated_time=r_data['estimated_time'],
                price=r_data['price'],
                status='active',
            )
            db.session.add(route)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 条车/船路线')
    else:
        print('路线数据已存在')


def create_performances():
    performances = [
        {
            'name': '山水实景演出',
            'description': '大型山水实景演出，融合灯光、音乐、舞蹈',
            'location': '演艺广场',
            'duration': 60,
            'max_audience': 5000,
        },
        {
            'name': '民俗表演',
            'description': '传统民俗表演，包括舞龙、舞狮、杂技等',
            'location': '古镇风情区',
            'duration': 45,
            'max_audience': 1000,
        },
        {
            'name': '儿童互动剧',
            'description': '专为儿童设计的互动式舞台剧',
            'location': '儿童欢乐园',
            'duration': 30,
            'max_audience': 300,
        },
    ]
    
    created_count = 0
    for p_data in performances:
        existing = Performance.query.filter_by(name=p_data['name']).first()
        if not existing:
            p = Performance(**p_data, status='active')
            db.session.add(p)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 个演出项目')
    else:
        print('演出数据已存在')


def create_performance_schedules():
    performances = Performance.query.all()
    perf_map = {p.name: p for p in performances}
    
    now = datetime.now()
    today = now.replace(hour=0, minute=0, second=0, microsecond=0)
    
    schedules = []
    
    if '山水实景演出' in perf_map:
        for day_offset in range(7):
            schedule_date = today + timedelta(days=day_offset)
            schedules.append({
                'performance': perf_map['山水实景演出'],
                'start_time': schedule_date.replace(hour=19, minute=30),
                'location': '演艺广场',
                'max_audience': 5000,
            })
            schedules.append({
                'performance': perf_map['山水实景演出'],
                'start_time': schedule_date.replace(hour=21, minute=0),
                'location': '演艺广场',
                'max_audience': 5000,
            })
    
    if '民俗表演' in perf_map:
        for day_offset in range(7):
            schedule_date = today + timedelta(days=day_offset)
            for hour in [10, 14, 16]:
                schedules.append({
                    'performance': perf_map['民俗表演'],
                    'start_time': schedule_date.replace(hour=hour, minute=0),
                    'location': '古镇风情区',
                    'max_audience': 1000,
                })
    
    if '儿童互动剧' in perf_map:
        for day_offset in range(7):
            schedule_date = today + timedelta(days=day_offset)
            for hour in [11, 15, 17]:
                schedules.append({
                    'performance': perf_map['儿童互动剧'],
                    'start_time': schedule_date.replace(hour=hour, minute=0),
                    'location': '儿童欢乐园',
                    'max_audience': 300,
                })
    
    created_count = 0
    for s_data in schedules:
        existing = PerformanceSchedule.query.filter_by(
            performance_id=s_data['performance'].id,
            start_time=s_data['start_time'],
        ).first()
        if not existing:
            s = PerformanceSchedule(
                performance_id=s_data['performance'].id,
                start_time=s_data['start_time'],
                end_time=s_data['start_time'] + timedelta(minutes=s_data['performance'].duration),
                location=s_data['location'],
                current_audience=0,
                max_audience=s_data['max_audience'],
                status='scheduled',
            )
            db.session.add(s)
            created_count += 1
    
    if created_count > 0:
        db.session.commit()
        print(f'已创建 {created_count} 个演出场次')
    else:
        print('演出场次数据已存在')


def create_sample_guide():
    guide_user = User.query.filter_by(username='guide').first()
    if not guide_user:
        guide_user = User(
            username='guide',
            email='guide@example.com',
            phone='13800000010',
            real_name='张导游',
            id_card='110101198505051234',
            user_type='tourist',
            level='regular',
            status='active',
        )
        guide_user.set_password('guide123')
        db.session.add(guide_user)
        db.session.commit()
        print('导游用户已创建: guide / guide123')
    
    guide = Guide.query.filter_by(user_id=guide_user.id).first()
    if not guide:
        import uuid
        guide_no = f'GD{datetime.now().strftime("%Y%m%d")}{uuid.uuid4().hex[:6].upper()}'
        guide = Guide(
            user_id=guide_user.id,
            guide_no=guide_no,
            license_no='GUIDE-LIC-2024-001',
            level='senior',
            specialization='历史文化、自然景观讲解',
            languages='中文, English, 日语',
            rating=4.8,
            total_groups=156,
            total_reviews=89,
            status='active',
        )
        db.session.add(guide)
        db.session.commit()
        print('导游资料已创建')
    else:
        print('导游资料已存在')


def init_all_data():
    print('=' * 60)
    print('开始初始化示例数据...')
    print('=' * 60)
    
    with app.app_context():
        print('\n[1/10] 创建管理员用户...')
        create_admin_user()
        
        print('\n[2/10] 创建经理用户...')
        create_manager_user()
        
        print('\n[3/10] 创建测试游客...')
        create_test_tourist()
        
        print('\n[4/10] 创建旅行社数据...')
        create_travel_agencies()
        
        print('\n[5/10] 创建景点数据...')
        create_scenic_spots()
        
        print('\n[6/10] 创建门票类型...')
        create_ticket_types()
        
        print('\n[7/10] 创建车辆/船只数据...')
        create_vehicles()
        
        print('\n[8/10] 创建车/船路线...')
        create_vehicle_routes()
        
        print('\n[9/10] 创建演出项目...')
        create_performances()
        
        print('\n[10/10] 创建演出场次...')
        create_performance_schedules()
        
        print('\n[额外] 创建导游数据...')
        create_sample_guide()
    
    print('\n' + '=' * 60)
    print('示例数据初始化完成！')
    print('=' * 60)
    print('\n可用测试账号:')
    print('  管理员: admin / admin123')
    print('  经理: manager / manager123')
    print('  游客: tourist / tourist123')
    print('  导游: guide / guide123')
    print('\n数据库位置: tourism_system.db')


if __name__ == '__main__':
    init_all_data()
