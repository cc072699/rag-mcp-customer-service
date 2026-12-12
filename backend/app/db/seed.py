from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.app.db.models import AfterSalesTicket, Customer, Inventory, Order, Product, Shipment
from backend.app.db.session import get_db_session, init_db


def seed_business_data(db: Session) -> dict[str, int]:
    """Idempotently seed production-grade 3C/camera electronic rental data for 深域租机."""
    now = datetime.now(timezone.utc)
    created = {"customers": 0, "products": 0, "orders": 0, "shipments": 0, "inventory": 0, "tickets": 0}

    customers_data = [
        Customer(customer_id="CUS-2001", name="陈思琪", phone="138****6621", tier="黑金会员", total_spend_cny=4680.0, orders_count=9, preferred_size="芝麻780免押", city="深圳市", default_address="深圳市南山区科技园科苑路15号科兴科学园B栋", tags="旅行Vlog博主 · 高频租Pocket3与微单 · 常用同城闪送", created_at=now - timedelta(days=240)),
        Customer(customer_id="CUS-2002", name="林雨晴", phone="139****8814", tier="黑金会员", total_spend_cny=5920.0, orders_count=7, preferred_size="芝麻755免押", city="深圳市", default_address="深圳市福田区益田路5033号平安金融中心南塔", tags="商业人像摄影师 · 偏好索尼E口全画幅", created_at=now - timedelta(days=190)),
        Customer(customer_id="CUS-2003", name="周明轩", phone="136****2093", tier="银卡会员", total_spend_cny=1380.0, orders_count=5, preferred_size="芝麻710免押", city="广州市", default_address="广州市天河区体育西路191号中石化大厦", tags="演唱会常客 · 偏好三星S24U百倍变焦", created_at=now - timedelta(days=130)),
        Customer(customer_id="CUS-2004", name="苏婉宁", phone="158****4410", tier="银卡会员", total_spend_cny=2150.0, orders_count=4, preferred_size="芝麻720免押", city="杭州市", default_address="杭州市西湖区文三路90号东部软件园", tags="胶片风旅拍爱好者 · 常租富士X100VI", created_at=now - timedelta(days=115)),
        Customer(customer_id="CUS-2005", name="张志远", phone="137****9905", tier="企业客户", total_spend_cny=24600.0, orders_count=4, preferred_size="企业授信免押", city="深圳市", default_address="深圳市南山区后海总部基地航天科技广场A座", tags="科技展会负责人 · 需6%租赁专票与批量MacBook", created_at=now - timedelta(days=160)),
        Customer(customer_id="CUS-2006", name="赵梦瑶", phone="186****3128", tier="黑金会员", total_spend_cny=3840.0, orders_count=6, preferred_size="芝麻790免押", city="深圳市", default_address="深圳市南山区前海嘉里中心T2栋", tags="户外航拍玩家 · 偏好大疆Air3S与门店自提", created_at=now - timedelta(days=210)),
        Customer(customer_id="CUS-2007", name="王悦然", phone="135****7742", tier="普通会员", total_spend_cny=420.0, orders_count=2, preferred_size="芝麻680免押", city="广州市", default_address="广州市天河区珠江新城花城大道85号", tags="小红书新客 · 周末演唱会租机", created_at=now - timedelta(days=28)),
        Customer(customer_id="CUS-2008", name="李嘉豪", phone="188****5509", tier="银卡会员", total_spend_cny=1890.0, orders_count=4, preferred_size="芝麻705免押", city="杭州市", default_address="杭州市滨江区江南大道588号恒鑫大厦", tags="主机与VR玩家 · 周末常租PS5与Quest3", created_at=now - timedelta(days=75)),
        Customer(customer_id="CUS-2009", name="许知夏", phone="139****0684", tier="黑金会员", total_spend_cny=6750.0, orders_count=11, preferred_size="芝麻810免押", city="深圳市", default_address="深圳市南山区高新中二道软件园二期", tags="独立视频创作者 · 全套索尼+稳定器复购客", created_at=now - timedelta(days=310)),
        Customer(customer_id="CUS-2010", name="沈清欢", phone="150****9132", tier="银卡会员", total_spend_cny=1620.0, orders_count=3, preferred_size="芝麻695免押", city="广州市", default_address="广州市越秀区环市东路367号白云宾馆写字楼", tags="短期差旅办公 · 偏好iPad Pro与投影仪", created_at=now - timedelta(days=145)),
        Customer(customer_id="CUS-2011", name="顾明诚", phone="189****2276", tier="企业客户", total_spend_cny=19200.0, orders_count=3, preferred_size="企业授信免押", city="杭州市", default_address="杭州市余杭区文一西路998号海创园", tags="影视广告制片 · 剧组批量租微单与镜头", created_at=now - timedelta(days=98)),
        Customer(customer_id="CUS-2012", name="唐小渔", phone="137****6041", tier="普通会员", total_spend_cny=540.0, orders_count=2, preferred_size="芝麻665免押", city="深圳市", default_address="深圳市福田区车公庙泰然九路皇冠科技园", tags="周末露营爱好者 · 常租便携投影与Pocket3", created_at=now - timedelta(days=19)),
    ]
    for c in customers_data:
        if db.get(Customer, c.customer_id) is None:
            db.add(c)
            created["customers"] += 1

    # tag_price_cny = 标准日租价, member_price_cny = 7天周租日均价(72折), sizes = 标配清单, fabric = 核心参数
    products_data = [
        Product(sku="SY-POCKET3", name="大疆 Osmo Pocket 3 全能套装", category="影像Vlog", color="曜石黑", sizes="配128G卡+续航手柄+无线麦", fabric="1英寸CMOS · 4K120P · 三轴机械增稳", tag_price_cny=55.0, member_price_cny=39.0, image_url="/images/gear-pocket3.jpg", monthly_sales=842, is_active=True),
        Product(sku="SY-A7M4", name="索尼 Alpha 7 IV 全画幅微单机身", category="专业相机", color="专业黑", sizes="配2块原电+128G V60卡+读卡器", fabric="3300万像素全画幅 · 4K60P 10bit · 索尼E口", tag_price_cny=158.0, member_price_cny=114.0, image_url="/images/gear-a7m4.jpg", monthly_sales=436, is_active=True),
        Product(sku="SY-X100VI", name="富士 X100VI 复古旁轴数码相机", category="专业相机", color="银黑复古", sizes="配2块电池+128G卡+UV镜+肩带", fabric="4020万像素 · 20种胶片模拟 · 机身五轴防抖", tag_price_cny=119.0, member_price_cny=86.0, image_url="/images/gear-x100vi.jpg", monthly_sales=518, is_active=True),
        Product(sku="SY-S24U", name="三星 Galaxy S24 Ultra 演唱会神器", category="演唱会租机", color="钛灰", sizes="配20000mAh快充宝+防丢挂绳", fabric="2亿主摄+100倍空间变焦 · 暗光防抖 · 免安检", tag_price_cny=79.0, member_price_cny=57.0, image_url="/images/gear-s24u.jpg", monthly_sales=964, is_active=True),
        Product(sku="SY-AIR3S", name="大疆 Air 3S 畅飞三电航拍套装", category="航拍稳定", color="浅钛灰", sizes="配3块电池+充电管家+128G卡", fabric="1英寸广角+70mm中长焦双摄 · 全向避障 · 45min续航", tag_price_cny=138.0, member_price_cny=99.0, image_url="/images/gear-air3s.jpg", monthly_sales=385, is_active=True),
        Product(sku="SY-MBP14", name="MacBook Pro 14 (M4 Pro 24G+1TB)", category="办公算力", color="深空黑", sizes="配96W原装快充+磁吸线+内胆包", fabric="M4 Pro芯片 · 24GB统一内存 · 1TB SSD · 开机密码888888", tag_price_cny=109.0, member_price_cny=78.0, image_url="/images/gear-mbp14.jpg", monthly_sales=312, is_active=True),
        Product(sku="SY-SIGMA2470", name="适马 24-70mm F2.8 DG DN II (索尼E口)", category="专业相机", color="哑光黑", sizes="配原装遮光罩+UV保护镜+镜头袋", fabric="恒定F2.8大光圈 · 仅适配索尼E卡口全画幅/半画幅", tag_price_cny=68.0, member_price_cny=49.0, image_url="/images/gear-sigma2470.jpg", monthly_sales=294, is_active=True),
        Product(sku="SY-RS4PRO", name="大疆 RS4 Pro 专业三轴稳定器", category="航拍稳定", color="碳纤黑", sizes="配快装板+控制线+便携三脚架", fabric="4.5kg超强负载 · 原生竖拍切换 · 自动轴锁", tag_price_cny=65.0, member_price_cny=47.0, image_url="/images/gear-rs4pro.jpg", monthly_sales=248, is_active=True),
        Product(sku="SY-IPAD13", name="iPad Pro 13 (M4) + Apple Pencil Pro", category="办公算力", color="深空灰", sizes="配妙控键盘+Pencil Pro+35W快充", fabric="双层串联OLED · M4芯片 · 适合插画/批注/现场演示", tag_price_cny=75.0, member_price_cny=54.0, image_url="/images/gear-ipad13.jpg", monthly_sales=276, is_active=True),
        Product(sku="SY-PS5PRO", name="索尼 PS5 Pro 双手柄主机套装", category="影音娱乐", color="极地白", sizes="配2个DualSense手柄+HDMI2.1线", fabric="2TB SSD · 4K光线追踪 · 聚会轰趴即插即玩", tag_price_cny=69.0, member_price_cny=49.0, image_url="/images/gear-ps5pro.jpg", monthly_sales=338, is_active=True),
        Product(sku="SY-XGIMI", name="极米 RS10 4K 三色激光云台投影仪", category="影音娱乐", color="晨曦银", sizes="配云台支架+遥控器+收纳箱", fabric="4K超清护眼三色激光 · 昼夜清晰 · 露营/居家巨幕", tag_price_cny=59.0, member_price_cny=42.0, image_url="/images/gear-xgimi.jpg", monthly_sales=265, is_active=True),
        Product(sku="SY-QUEST3", name="Meta Quest 3 (512GB) MR 混合现实头显", category="影音娱乐", color="纯净白", sizes="配双手柄+精英头带+便携包", fabric="4K+ Pancake光学镜片 · 全彩透视 · 支持PC串流", tag_price_cny=72.0, member_price_cny=52.0, image_url="/images/gear-quest3.jpg", monthly_sales=219, is_active=True),
    ]
    for p in products_data:
        if db.get(Product, p.sku) is None:
            db.add(p)
            created["products"] += 1

    orders_data = [
        Order(order_id="SY-20261210-8841", customer_name="陈思琪", customer_email="138****6621", channel="微信小程序", sku="SY-POCKET3", product_name="大疆 Osmo Pocket 3 全能套装（租期 3 天 · 芝麻免押）", quantity=1, amount_usd=140.00, status="SHIPPED", warehouse="深圳海岸城体验店", shipping_address="深圳市南山区科技园科苑路15号科兴科学园B栋", created_at=now - timedelta(hours=3)),
        Order(order_id="SY-20261208-7720", customer_name="林雨晴", customer_email="139****8814", channel="微信小程序", sku="SY-A7M4", product_name="索尼 Alpha 7 IV 全画幅微单（租期 5 天 + 安心保）", quantity=1, amount_usd=780.00, status="DELIVERED", warehouse="深圳万象天地取还点", shipping_address="深圳市福田区益田路5033号平安金融中心南塔", created_at=now - timedelta(days=4), delivered_at=now - timedelta(days=2)),
        Order(order_id="SY-20261209-6519", customer_name="周明轩", customer_email="136****2093", channel="小红书旗舰店", sku="SY-S24U", product_name="三星 Galaxy S24 Ultra 演唱会神器（租期 3 天）", quantity=1, amount_usd=201.00, status="DELIVERED", warehouse="广州天环广场店", shipping_address="广州市天河区体育西路191号中石化大厦", created_at=now - timedelta(days=3), delivered_at=now - timedelta(days=1)),
        Order(order_id="SY-20261210-5902", customer_name="苏婉宁", customer_email="158****4410", channel="抖音官方店", sku="SY-X100VI", product_name="富士 X100VI 复古旁轴相机（租期 4 天 · 芝麻免押）", quantity=1, amount_usd=405.00, status="SHIPPED", warehouse="杭州湖滨银泰店", shipping_address="杭州市西湖区文三路90号东部软件园", created_at=now - timedelta(days=1)),
        Order(order_id="SY-20261209-5108", customer_name="赵梦瑶", customer_email="186****3128", channel="微信小程序", sku="SY-AIR3S", product_name="大疆 Air 3S 畅飞三电套装（租期 7 天 · 双程包邮）", quantity=1, amount_usd=693.00, status="DELIVERED", warehouse="深圳海岸城体验店", shipping_address="深圳市南山区前海嘉里中心T2栋", created_at=now - timedelta(days=2), delivered_at=now - timedelta(days=1)),
        Order(order_id="SY-20261211-4920", customer_name="王悦然", customer_email="135****7742", channel="小红书旗舰店", sku="SY-S24U", product_name="三星 Galaxy S24 Ultra 演唱会神器（租期 2 天）", quantity=1, amount_usd=158.00, status="SHIPPED", warehouse="广州天环广场店", shipping_address="广州市天河区珠江新城花城大道85号", created_at=now - timedelta(hours=4)),
        Order(order_id="SY-20261206-4311", customer_name="李嘉豪", customer_email="188****5509", channel="微信小程序", sku="SY-PS5PRO", product_name="索尼 PS5 Pro 双手柄套装（租期 3 天）", quantity=1, amount_usd=176.00, status="DELIVERED", warehouse="杭州湖滨银泰店", shipping_address="杭州市滨江区江南大道588号恒鑫大厦", created_at=now - timedelta(days=5), delivered_at=now - timedelta(days=3)),
        Order(order_id="SY-20261211-4012", customer_name="许知夏", customer_email="139****0684", channel="微信小程序", sku="SY-SIGMA2470", product_name="适马 24-70mm F2.8 (索尼E口 · 租期 3 天)", quantity=1, amount_usd=173.00, status="PROCESSING", warehouse="深圳万象天地取还点", shipping_address="深圳市南山区高新中二道软件园二期", created_at=now - timedelta(hours=2)),
        Order(order_id="SY-20261210-3890", customer_name="沈清欢", customer_email="150****9132", channel="淘宝官方店", sku="SY-IPAD13", product_name="iPad Pro 13 + Apple Pencil Pro（租期 5 天）", quantity=1, amount_usd=319.00, status="SHIPPED", warehouse="广州天环广场店", shipping_address="广州市越秀区环市东路367号白云宾馆写字楼", created_at=now - timedelta(hours=18)),
        Order(order_id="SY-20261209-3655", customer_name="唐小渔", customer_email="137****6041", channel="抖音官方店", sku="SY-XGIMI", product_name="极米 RS10 4K 激光投影仪（租期 3 天）", quantity=1, amount_usd=150.00, status="DELIVERED", warehouse="深圳海岸城体验店", shipping_address="深圳市福田区车公庙泰然九路皇冠科技园", created_at=now - timedelta(days=2), delivered_at=now - timedelta(hours=14)),
        Order(order_id="SY-20261208-3401", customer_name="陈思琪", customer_email="138****6621", channel="线下门店自提", sku="SY-RS4PRO", product_name="大疆 RS4 Pro 专业三轴稳定器（租期 3 天）", quantity=1, amount_usd=166.00, status="DELIVERED", warehouse="深圳海岸城体验店", shipping_address="深圳市南山区科技园科苑路15号科兴科学园B栋", created_at=now - timedelta(days=3), delivered_at=now - timedelta(days=3)),
        Order(order_id="SY-20261207-3188", customer_name="张志远", customer_email="137****9905", channel="企业对公团租", sku="SY-MBP14", product_name="MacBook Pro 14 (M4 Pro) 展会演示机（12 台 · 租期 5 天）", quantity=12, amount_usd=4905.00, status="DELIVERED", warehouse="深圳海岸城体验店", shipping_address="深圳市南山区后海总部基地航天科技广场A座", created_at=now - timedelta(days=6), delivered_at=now - timedelta(days=1)),
        Order(order_id="SY-20261211-2974", customer_name="赵梦瑶", customer_email="186****3128", channel="微信小程序", sku="SY-QUEST3", product_name="Meta Quest 3 (512GB) MR 头显（租期 3 天）", quantity=1, amount_usd=184.00, status="PROCESSING", warehouse="深圳万象天地取还点", shipping_address="深圳市南山区前海嘉里中心T2栋", created_at=now - timedelta(minutes=50)),
        Order(order_id="SY-20261205-2710", customer_name="林雨晴", customer_email="139****8814", channel="微信小程序", sku="SY-RS4PRO", product_name="大疆 RS4 Pro 稳定器（发货前取消退全款）", quantity=1, amount_usd=195.00, status="REFUNDED", warehouse="深圳万象天地取还点", shipping_address="深圳市福田区益田路5033号平安金融中心南塔", created_at=now - timedelta(days=6), delivered_at=now - timedelta(days=4)),
        Order(order_id="SY-20261210-2509", customer_name="顾明诚", customer_email="189****2276", channel="企业对公团租", sku="SY-A7M4", product_name="索尼 A7M4 + 镜头剧组套装（6 套 · 租期 7 天）", quantity=6, amount_usd=4104.00, status="SHIPPED", warehouse="杭州湖滨银泰店", shipping_address="杭州市余杭区文一西路998号海创园", created_at=now - timedelta(days=1)),
        Order(order_id="SY-20261211-2190", customer_name="周明轩", customer_email="136****2093", channel="微信小程序", sku="SY-POCKET3", product_name="大疆 Osmo Pocket 3 全能套装（租期 2 天）", quantity=1, amount_usd=110.00, status="PROCESSING", warehouse="广州天环广场店", shipping_address="广州市天河区体育西路191号中石化大厦", created_at=now - timedelta(minutes=25)),
    ]
    for o in orders_data:
        if db.get(Order, o.order_id) is None:
            db.add(o)
            created["orders"] += 1

    shipments_data = [
        Shipment(tracking_no="SF-SZ-99812044", order_id="SY-20261210-8841", carrier="顺丰同城闪送", status="CUSTOMS_DELAY", current_location="深圳市南山区深南大道（雨天骑手爆单延误）", delay_hours=45, estimated_delivery="预计 15 分钟内送达（已超时 45 分钟，可领 ¥30 租机券）", events_json=json.dumps([{"time": "今日 09:40", "location": "深圳海岸城体验店", "desc": "已完成满电检测、酒精清洁并加套防震防水袋打包"}, {"time": "今日 09:52", "location": "南山区文心五路", "desc": "顺丰同城骑手李师傅已取机出发"}, {"time": "今日 10:48", "location": "南山区科技园附近", "desc": "因南山阵雨单量激增已超时 45 分钟，骑手距收货地 600 米"}], ensure_ascii=False)),
        Shipment(tracking_no="SF14889021003", order_id="SY-20261208-7720", carrier="顺丰特快", status="DELIVERED", current_location="深圳市福田区平安金融中心", delay_hours=0, estimated_delivery="已签收（验机正常）", events_json=json.dumps([{"time": "12-08 16:10", "location": "深圳万象天地取还点", "desc": "机身SN核验完毕，顺丰保价揽收"}, {"time": "12-09 10:25", "location": "深圳市福田区", "desc": "本人已签收开箱"}], ensure_ascii=False)),
        Shipment(tracking_no="SF14889025511", order_id="SY-20261209-6519", carrier="顺丰特快", status="DELIVERED", current_location="广州市天河区", delay_hours=0, estimated_delivery="已签收", events_json=json.dumps([{"time": "12-09 15:00", "location": "广州天环广场店", "desc": "已配满电充电宝打包发出"}, {"time": "12-10 11:18", "location": "广州市天河区", "desc": "本人已签收"}], ensure_ascii=False)),
        Shipment(tracking_no="SF14889029901", order_id="SY-20261210-5902", carrier="顺丰特快", status="DELIVERY_FAILED", current_location="杭州市西湖区文三路网点", delay_hours=12, estimated_delivery="需核对新收货地址后重派", events_json=json.dumps([{"time": "12-10 17:30", "location": "杭州湖滨银泰店", "desc": "门店保价打包发出"}, {"time": "今日 09:30", "location": "杭州市西湖区", "desc": "写字楼前台暂拒代收高价值数码件，待联系重派"}], ensure_ascii=False)),
        Shipment(tracking_no="SF-GZ-88210492", order_id="SY-20261211-4920", carrier="顺丰同城闪送", status="IN_TRANSIT", current_location="广州市天河区天河路（骑手配送中）", delay_hours=0, estimated_delivery="预计 25 分钟内送达", events_json=json.dumps([{"time": "今日 10:15", "location": "广州天环广场店", "desc": "已完成清洁贴膜并交接闪送骑手"}, {"time": "今日 10:28", "location": "天河区体育西路", "desc": "骑手正在前往珠江新城花城大道，距离 1.1 公里"}], ensure_ascii=False)),
    ]
    for s in shipments_data:
        if db.get(Shipment, s.tracking_no) is None:
            db.add(s)
            created["shipments"] += 1

    if db.query(Inventory).count() == 0:
        inventory_rows = [
            Inventory(sku="SY-POCKET3", product_name="大疆 Osmo Pocket 3 全能套装", warehouse="深圳海岸城体验店", available_qty=9, safety_stock=4, restock_eta="现货可立即 2 小时闪送", unit_price_usd=55.00),
            Inventory(sku="SY-POCKET3", product_name="大疆 Osmo Pocket 3 全能套装", warehouse="深圳万象天地取还点", available_qty=2, safety_stock=4, restock_eta="仅余 2 台，今晚归还整备 6 台", unit_price_usd=55.00),
            Inventory(sku="SY-POCKET3", product_name="大疆 Osmo Pocket 3 全能套装", warehouse="广州天环广场店", available_qty=0, safety_stock=4, restock_eta="今日档期已满，明日 10:00 释出 5 台", unit_price_usd=55.00),
            Inventory(sku="SY-POCKET3", product_name="大疆 Osmo Pocket 3 全能套装", warehouse="杭州湖滨银泰店", available_qty=11, safety_stock=4, restock_eta="现货充足，支持到店试机", unit_price_usd=55.00),
            Inventory(sku="SY-S24U", product_name="三星 Galaxy S24 Ultra 演唱会神器", warehouse="深圳海岸城体验店", available_qty=18, safety_stock=8, restock_eta="演唱会备机充足，配满电充电宝", unit_price_usd=79.00),
            Inventory(sku="SY-S24U", product_name="三星 Galaxy S24 Ultra 演唱会神器", warehouse="广州天环广场店", available_qty=14, safety_stock=8, restock_eta="现货充足，支持场馆闪送", unit_price_usd=79.00),
            Inventory(sku="SY-S24U", product_name="三星 Galaxy S24 Ultra 演唱会神器", warehouse="杭州湖滨银泰店", available_qty=12, safety_stock=6, restock_eta="现货充足", unit_price_usd=79.00),
            Inventory(sku="SY-A7M4", product_name="索尼 Alpha 7 IV 全画幅微单机身", warehouse="深圳海岸城体验店", available_qty=7, safety_stock=4, restock_eta="含双原电+V60卡现货", unit_price_usd=158.00),
            Inventory(sku="SY-A7M4", product_name="索尼 Alpha 7 IV 全画幅微单机身", warehouse="杭州湖滨银泰店", available_qty=6, safety_stock=4, restock_eta="现货充足", unit_price_usd=158.00),
            Inventory(sku="SY-X100VI", product_name="富士 X100VI 复古旁轴数码相机", warehouse="深圳万象天地取还点", available_qty=3, safety_stock=4, restock_eta="热门档期偏紧，建议提前锁机", unit_price_usd=119.00),
            Inventory(sku="SY-X100VI", product_name="富士 X100VI 复古旁轴数码相机", warehouse="杭州湖滨银泰店", available_qty=5, safety_stock=3, restock_eta="现货可提", unit_price_usd=119.00),
            Inventory(sku="SY-AIR3S", product_name="大疆 Air 3S 畅飞三电航拍套装", warehouse="深圳海岸城体验店", available_qty=8, safety_stock=4, restock_eta="三电满电现货", unit_price_usd=138.00),
            Inventory(sku="SY-AIR3S", product_name="大疆 Air 3S 畅飞三电航拍套装", warehouse="杭州湖滨银泰店", available_qty=6, safety_stock=4, restock_eta="现货充足", unit_price_usd=138.00),
            Inventory(sku="SY-MBP14", product_name="MacBook Pro 14 (M4 Pro 24G+1TB)", warehouse="深圳海岸城体验店", available_qty=24, safety_stock=8, restock_eta="支持企业展会批量团租直发", unit_price_usd=109.00),
            Inventory(sku="SY-MBP14", product_name="MacBook Pro 14 (M4 Pro 24G+1TB)", warehouse="广州天环广场店", available_qty=15, safety_stock=6, restock_eta="现货充足", unit_price_usd=109.00),
            Inventory(sku="SY-SIGMA2470", product_name="适马 24-70mm F2.8 (索尼E口)", warehouse="深圳万象天地取还点", available_qty=6, safety_stock=3, restock_eta="镜头清洁完毕可立即租出", unit_price_usd=68.00),
            Inventory(sku="SY-RS4PRO", product_name="大疆 RS4 Pro 专业三轴稳定器", warehouse="深圳海岸城体验店", available_qty=9, safety_stock=4, restock_eta="现货充足", unit_price_usd=65.00),
            Inventory(sku="SY-IPAD13", product_name="iPad Pro 13 + Apple Pencil Pro", warehouse="广州天环广场店", available_qty=11, safety_stock=5, restock_eta="全套配件现货", unit_price_usd=75.00),
            Inventory(sku="SY-PS5PRO", product_name="索尼 PS5 Pro 双手柄主机套装", warehouse="杭州湖滨银泰店", available_qty=8, safety_stock=4, restock_eta="周末热门，建议早订", unit_price_usd=69.00),
            Inventory(sku="SY-XGIMI", product_name="极米 RS10 4K 激光投影仪", warehouse="深圳海岸城体验店", available_qty=10, safety_stock=4, restock_eta="现货充足", unit_price_usd=59.00),
            Inventory(sku="SY-QUEST3", product_name="Meta Quest 3 (512GB) MR 头显", warehouse="深圳万象天地取还点", available_qty=5, safety_stock=3, restock_eta="已紫外线消毒，现货可租", unit_price_usd=72.00),
        ]
        db.add_all(inventory_rows)
        created["inventory"] = len(inventory_rows)

    sample_tickets = [
        AfterSalesTicket(ticket_id="TK-20261212-001", order_id="SY-20261208-7720", ticket_type="refund", priority="HIGH", status="PENDING_APPROVAL", risk_level="HIGH", requires_hitl=True, amount_usd=780.00, reason="林雨晴因商业拍摄改期，申请已签收的索尼 A7M4 提前退租并退还 ¥780（超 ¥500 风控线，待主管人工审批）"),
        AfterSalesTicket(ticket_id="TK-20261212-002", order_id="SY-20261209-6519", ticket_type="replacement", priority="LOW", status="RESOLVED", risk_level="LOW", requires_hitl=False, amount_usd=201.00, reason="周明轩反馈三星 S24 Ultra 包装漏发备用快充线，申请免费同城补发", resolution_note="已核对出库录像，广州天环广场店已通过闪送 40 分钟免费补发原装快充线并赠送 ¥20 关怀券。"),
    ]
    for tk in sample_tickets:
        if db.get(AfterSalesTicket, tk.ticket_id) is None:
            db.add(tk)
            created["tickets"] += 1

    db.flush()
    return created


def ensure_seeded() -> dict[str, int]:
    init_db()
    with get_db_session() as db:
        return seed_business_data(db)
