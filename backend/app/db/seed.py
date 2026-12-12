from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone

from sqlalchemy.orm import Session

from backend.app.db.models import AfterSalesTicket, Customer, Inventory, Order, Product, Shipment
from backend.app.db.session import get_db_session, init_db


def seed_business_data(db: Session) -> dict[str, int]:
    """Idempotently seed rich production-grade domestic apparel data (12 products, 16 orders, 12 customers)."""
    now = datetime.now(timezone.utc)
    created = {"customers": 0, "products": 0, "orders": 0, "shipments": 0, "inventory": 0, "tickets": 0}

    customers_data = [
        Customer(customer_id="CUS-1001", name="陈思琪", phone="138****6621", tier="黑金会员", total_spend_cny=6420.0, orders_count=7, preferred_size="M码", city="深圳市", default_address="深圳市南山区科技园科苑路15号科兴科学园B栋", tags="高频复购 · 偏好羊绒大衣 · 常用同城闪送", created_at=now - timedelta(days=240)),
        Customer(customer_id="CUS-1002", name="林雨晴", phone="139****8814", tier="黑金会员", total_spend_cny=4890.0, orders_count=5, preferred_size="L码", city="深圳市", default_address="深圳市福田区益田路5033号平安金融中心南塔", tags="职场通勤风 · 对尺码版型敏感", created_at=now - timedelta(days=190)),
        Customer(customer_id="CUS-1003", name="周明轩", phone="136****2093", tier="银卡会员", total_spend_cny=1960.0, orders_count=4, preferred_size="L码", city="广州市", default_address="广州市天河区体育西路191号中石化大厦", tags="休闲卫衣爱好者 · 关注性价比", created_at=now - timedelta(days=130)),
        Customer(customer_id="CUS-1004", name="苏婉宁", phone="158****4410", tier="银卡会员", total_spend_cny=2380.0, orders_count=4, preferred_size="S码", city="杭州市", default_address="杭州市西湖区文三路90号东部软件园", tags="真丝衬衫忠实客 · 注重洗护保养", created_at=now - timedelta(days=115)),
        Customer(customer_id="CUS-1005", name="张志远", phone="137****9905", tier="企业客户", total_spend_cny=18600.0, orders_count=3, preferred_size="L码", city="深圳市", default_address="深圳市南山区后海总部基地航天科技广场A座", tags="企业团购负责人 · 需13%专票与Logo刺绣", created_at=now - timedelta(days=160)),
        Customer(customer_id="CUS-1006", name="赵梦瑶", phone="186****3128", tier="黑金会员", total_spend_cny=5210.0, orders_count=6, preferred_size="M码", city="深圳市", default_address="深圳市南山区前海嘉里中心T2栋", tags="高客单VIP · 偏好门店试穿自提", created_at=now - timedelta(days=210)),
        Customer(customer_id="CUS-1007", name="王悦然", phone="135****7742", tier="普通会员", total_spend_cny=598.0, orders_count=2, preferred_size="M码", city="广州市", default_address="广州市天河区珠江新城花城大道85号", tags="新客转化 · 抖音旗舰店来源", created_at=now - timedelta(days=28)),
        Customer(customer_id="CUS-1008", name="李嘉豪", phone="188****5509", tier="银卡会员", total_spend_cny=1450.0, orders_count=3, preferred_size="XL码", city="杭州市", default_address="杭州市滨江区江南大道588号恒鑫大厦", tags="偏好宽松版型 · 冬季羽绒/卫衣客群", created_at=now - timedelta(days=75)),
        Customer(customer_id="CUS-1009", name="许知夏", phone="139****0684", tier="黑金会员", total_spend_cny=7340.0, orders_count=9, preferred_size="S码", city="深圳市", default_address="深圳市南山区高新中二道软件园二期", tags="高价值老客 · 偏好真丝与羊绒系列", created_at=now - timedelta(days=310)),
        Customer(customer_id="CUS-1010", name="沈清欢", phone="150****9132", tier="银卡会员", total_spend_cny=2190.0, orders_count=4, preferred_size="M码", city="广州市", default_address="广州市越秀区环市东路367号白云宾馆写字楼", tags="法式通勤风 · 偏好半身裙与衬衫", created_at=now - timedelta(days=145)),
        Customer(customer_id="CUS-1011", name="顾明诚", phone="189****2276", tier="企业客户", total_spend_cny=12400.0, orders_count=2, preferred_size="XL码", city="杭州市", default_address="杭州市余杭区文一西路998号海创园", tags="互联网公司行政采购 · 团购卫衣常客", created_at=now - timedelta(days=98)),
        Customer(customer_id="CUS-1012", name="唐小渔", phone="137****6041", tier="普通会员", total_spend_cny=728.0, orders_count=2, preferred_size="S码", city="深圳市", default_address="深圳市福田区车公庙泰然九路皇冠科技园", tags="年轻白领 · 偏好牛仔裤与针织衫", created_at=now - timedelta(days=19)),
    ]
    for c in customers_data:
        if db.get(Customer, c.customer_id) is None:
            db.add(c)
            created["customers"] += 1

    products_data = [
        Product(sku="QMY-COAT01", name="双面羊绒中长款大衣", category="大衣外套", color="经典驼色", sizes="S / M / L / XL", fabric="90%澳洲美利奴羊毛 + 10%内蒙古山羊绒", tag_price_cny=899.0, member_price_cny=827.0, image_url="/images/product-coat.jpg", monthly_sales=428, is_active=True),
        Product(sku="QMY-HOOD02", name="新疆长绒棉加绒连帽卫衣", category="卫衣针织", color="奶白色", sizes="S / M / L / XL", fabric="420g新疆长绒棉 + 细腻奥粒绒内里", tag_price_cny=269.0, member_price_cny=248.0, image_url="/images/product-hoodie.jpg", monthly_sales=912, is_active=True),
        Product(sku="QMY-SHIRT03", name="重磅真丝垂感衬衫", category="衬衫上装", color="香槟象牙白", sizes="S / M / L", fabric="100% 6A级19姆米桑蚕丝", tag_price_cny=399.0, member_price_cny=367.0, image_url="/images/product-shirt.jpg", monthly_sales=356, is_active=True),
        Product(sku="QMY-JEANS04", name="高腰直筒微弹牛仔裤", category="裤装", color="复古水洗蓝", sizes="S / M / L / XL", fabric="98%精梳棉 + 2%氨纶微弹丹宁", tag_price_cny=229.0, member_price_cny=210.0, image_url="/images/product-jeans.jpg", monthly_sales=645, is_active=True),
        Product(sku="QMY-DOWN05", name="轻盈90白鸭绒短款羽绒服", category="大衣外套", color="燕麦浅灰", sizes="S / M / L / XL", fabric="90%高蓬松白鸭绒 + 防泼水哑光面料", tag_price_cny=699.0, member_price_cny=643.0, image_url="/images/product-down.jpg", monthly_sales=310, is_active=True),
        Product(sku="QMY-SCARF06", name="内蒙古纯羊绒礼盒围巾", category="配饰", color="暖燕麦色", sizes="均码 (200×70cm)", fabric="100%内蒙古阿拉善山羊绒", tag_price_cny=329.0, member_price_cny=299.0, image_url="/images/product-scarf.jpg", monthly_sales=520, is_active=True),
        Product(sku="QMY-KNIT07", name="美利奴纯羊毛半高领打底衫", category="卫衣针织", color="柔雾米白", sizes="S / M / L", fabric="100%澳洲超细美利奴羊毛（可贴身穿不扎）", tag_price_cny=299.0, member_price_cny=275.0, image_url="/images/product-knit.jpg", monthly_sales=584, is_active=True),
        Product(sku="QMY-TRENCH08", name="防风防泼水英伦中长风衣", category="大衣外套", color="卡其沙色", sizes="S / M / L / XL", fabric="高密精梳棉混纺 + 三防防泼水涂层", tag_price_cny=599.0, member_price_cny=551.0, image_url="/images/product-trench.jpg", monthly_sales=274, is_active=True),
        Product(sku="QMY-TROUS09", name="高腰垂感微喇西装裤", category="裤装", color="深炭黑", sizes="S / M / L / XL", fabric="三醋酸混纺垂感抗皱面料", tag_price_cny=259.0, member_price_cny=238.0, image_url="/images/product-trousers.jpg", monthly_sales=462, is_active=True),
        Product(sku="QMY-SKIRT10", name="重磅醋酸缎面鱼尾半身裙", category="裙装", color="香槟金", sizes="S / M / L", fabric="82%进口三醋酸 + 18%桑蚕丝", tag_price_cny=349.0, member_price_cny=321.0, image_url="/images/product-skirt.jpg", monthly_sales=298, is_active=True),
        Product(sku="QMY-CARDI11", name="法式绞花精纺羊毛开衫", category="卫衣针织", color="奶油杏色", sizes="S / M / L", fabric="70%澳洲羊毛 + 30%羊驼绒", tag_price_cny=429.0, member_price_cny=395.0, image_url="/images/product-cardigan.jpg", monthly_sales=389, is_active=True),
        Product(sku="QMY-TOTE12", name="头层植鞣牛皮通勤托特包", category="配饰", color="焦糖棕", sizes="大号（可装14寸电脑）", fabric="意大利进口头层植鞣小牛皮", tag_price_cny=569.0, member_price_cny=523.0, image_url="/images/product-tote.jpg", monthly_sales=215, is_active=True),
    ]
    for p in products_data:
        if db.get(Product, p.sku) is None:
            db.add(p)
            created["products"] += 1

    orders_data = [
        Order(order_id="QM-20261208-8841", customer_name="陈思琪", customer_email="138****6621", channel="微信小程序", sku="QMY-COAT01", product_name="双面羊绒中长款大衣（驼色 · M码）", quantity=1, amount_usd=899.00, status="SHIPPED", warehouse="深圳海岸城旗舰店", shipping_address="深圳市南山区科技园科苑路15号科兴科学园B栋", created_at=now - timedelta(hours=3)),
        Order(order_id="QM-20261206-7720", customer_name="林雨晴", customer_email="139****8814", channel="天猫旗舰店", sku="QMY-COAT01", product_name="双面羊绒中长款大衣（驼色 · L码）", quantity=1, amount_usd=899.00, status="DELIVERED", warehouse="深圳万象天地店", shipping_address="深圳市福田区益田路5033号平安金融中心南塔", created_at=now - timedelta(days=4), delivered_at=now - timedelta(days=2)),
        Order(order_id="QM-20261207-6519", customer_name="周明轩", customer_email="136****2093", channel="微信小程序", sku="QMY-HOOD02", product_name="新疆长绒棉加绒连帽卫衣（奶白色 · L码）", quantity=1, amount_usd=269.00, status="DELIVERED", warehouse="广州天环广场店", shipping_address="广州市天河区体育西路191号中石化大厦", created_at=now - timedelta(days=3), delivered_at=now - timedelta(days=1)),
        Order(order_id="QM-20261209-5902", customer_name="苏婉宁", customer_email="158****4410", channel="抖音旗舰店", sku="QMY-SHIRT03", product_name="重磅真丝垂感衬衫（香槟象牙白 · S码）", quantity=1, amount_usd=399.00, status="SHIPPED", warehouse="杭州湖滨银泰店", shipping_address="杭州市西湖区文三路90号东部软件园", created_at=now - timedelta(days=1)),
        Order(order_id="QM-20261209-5108", customer_name="赵梦瑶", customer_email="186****3128", channel="微信小程序", sku="QMY-SCARF06", product_name="内蒙古纯羊绒礼盒围巾（暖燕麦色）", quantity=2, amount_usd=598.00, status="DELIVERED", warehouse="深圳海岸城旗舰店", shipping_address="深圳市南山区前海嘉里中心T2栋", created_at=now - timedelta(days=2), delivered_at=now - timedelta(days=1)),
        Order(order_id="QM-20261210-4920", customer_name="王悦然", customer_email="135****7742", channel="抖音旗舰店", sku="QMY-JEANS04", product_name="高腰直筒微弹牛仔裤（复古蓝 · M码）", quantity=1, amount_usd=229.00, status="SHIPPED", warehouse="广州天环广场店", shipping_address="广州市天河区珠江新城花城大道85号", created_at=now - timedelta(hours=4)),
        Order(order_id="QM-20261205-4311", customer_name="李嘉豪", customer_email="188****5509", channel="天猫旗舰店", sku="QMY-DOWN05", product_name="轻盈90白鸭绒短款羽绒服（燕麦浅灰 · XL码）", quantity=1, amount_usd=643.00, status="DELIVERED", warehouse="杭州湖滨银泰店", shipping_address="杭州市滨江区江南大道588号恒鑫大厦", created_at=now - timedelta(days=5), delivered_at=now - timedelta(days=3)),
        Order(order_id="QM-20261210-4012", customer_name="许知夏", customer_email="139****0684", channel="微信小程序", sku="QMY-KNIT07", product_name="美利奴纯羊毛半高领打底衫（柔雾米白 · S码）", quantity=2, amount_usd=550.00, status="PROCESSING", warehouse="深圳万象天地店", shipping_address="深圳市南山区高新中二道软件园二期", created_at=now - timedelta(hours=2)),
        Order(order_id="QM-20261209-3890", customer_name="沈清欢", customer_email="150****9132", channel="天猫旗舰店", sku="QMY-SKIRT10", product_name="重磅醋酸缎面鱼尾半身裙（香槟金 · M码）", quantity=1, amount_usd=349.00, status="SHIPPED", warehouse="广州天环广场店", shipping_address="广州市越秀区环市东路367号白云宾馆写字楼", created_at=now - timedelta(hours=18)),
        Order(order_id="QM-20261208-3655", customer_name="唐小渔", customer_email="137****6041", channel="抖音旗舰店", sku="QMY-CARDI11", product_name="法式绞花精纺羊毛开衫（奶油杏色 · S码）", quantity=1, amount_usd=429.00, status="DELIVERED", warehouse="深圳海岸城旗舰店", shipping_address="深圳市福田区车公庙泰然九路皇冠科技园", created_at=now - timedelta(days=2), delivered_at=now - timedelta(hours=14)),
        Order(order_id="QM-20261207-3401", customer_name="陈思琪", customer_email="138****6621", channel="线下门店", sku="QMY-TOTE12", product_name="头层植鞣牛皮通勤托特包（焦糖棕 · 大号）", quantity=1, amount_usd=523.00, status="DELIVERED", warehouse="深圳海岸城旗舰店", shipping_address="深圳市南山区科技园科苑路15号科兴科学园B栋", created_at=now - timedelta(days=3), delivered_at=now - timedelta(days=3)),
        Order(order_id="QM-20261206-3188", customer_name="张志远", customer_email="137****9905", channel="企业团购", sku="QMY-HOOD02", product_name="新疆长绒棉加绒连帽卫衣（定制Logo团购）", quantity=30, amount_usd=7100.00, status="DELIVERED", warehouse="深圳海岸城旗舰店", shipping_address="深圳市南山区后海总部基地航天科技广场A座", created_at=now - timedelta(days=6), delivered_at=now - timedelta(days=1)),
        Order(order_id="QM-20261210-2974", customer_name="赵梦瑶", customer_email="186****3128", channel="微信小程序", sku="QMY-TRENCH08", product_name="防风防泼水英伦中长风衣（卡其沙色 · M码）", quantity=1, amount_usd=551.00, status="PROCESSING", warehouse="深圳万象天地店", shipping_address="深圳市南山区前海嘉里中心T2栋", created_at=now - timedelta(minutes=50)),
        Order(order_id="QM-20261204-2710", customer_name="林雨晴", customer_email="139****8814", channel="天猫旗舰店", sku="QMY-TROUS09", product_name="高腰垂感微喇西装裤（深炭黑 · L码）", quantity=1, amount_usd=259.00, status="REFUNDED", warehouse="深圳万象天地店", shipping_address="深圳市福田区益田路5033号平安金融中心南塔", created_at=now - timedelta(days=6), delivered_at=now - timedelta(days=4)),
        Order(order_id="QM-20261209-2509", customer_name="顾明诚", customer_email="189****2276", channel="企业团购", sku="QMY-DOWN05", product_name="轻盈90白鸭绒短款羽绒服（企业年终福利）", quantity=20, amount_usd=12300.00, status="SHIPPED", warehouse="杭州湖滨银泰店", shipping_address="杭州市余杭区文一西路998号海创园", created_at=now - timedelta(days=1)),
        Order(order_id="QM-20261210-2190", customer_name="周明轩", customer_email="136****2093", channel="微信小程序", sku="QMY-JEANS04", product_name="高腰直筒微弹牛仔裤（复古蓝 · L码）", quantity=1, amount_usd=210.00, status="PROCESSING", warehouse="广州天环广场店", shipping_address="广州市天河区体育西路191号中石化大厦", created_at=now - timedelta(minutes=25)),
    ]
    for o in orders_data:
        if db.get(Order, o.order_id) is None:
            db.add(o)
            created["orders"] += 1

    shipments_data = [
        Shipment(tracking_no="SF-SZ-99812044", order_id="QM-20261208-8841", carrier="顺丰同城闪送", status="CUSTOMS_DELAY", current_location="深圳市南山区深南大道（雨天骑手爆单延误）", delay_hours=45, estimated_delivery="预计 15 分钟内送达（已超时 45 分钟，可领 ¥20 关怀券）", events_json=json.dumps([{"time": "今日 09:40", "location": "深圳海岸城旗舰店", "desc": "门店已完成熨烫质检并加套防雨袋打包"}, {"time": "今日 09:52", "location": "南山区文心五路", "desc": "顺丰同城骑手李师傅已取件出发"}, {"time": "今日 10:48", "location": "南山区科技园附近", "desc": "因南山阵雨单量激增已超时 45 分钟，骑手距收货地 600 米"}], ensure_ascii=False)),
        Shipment(tracking_no="SF14889021003", order_id="QM-20261206-7720", carrier="顺丰标快", status="DELIVERED", current_location="深圳市福田区平安金融中心", delay_hours=0, estimated_delivery="已签收", events_json=json.dumps([{"time": "12-06 16:10", "location": "深圳万象天地店", "desc": "门店出库，顺丰已揽收"}, {"time": "12-08 10:25", "location": "深圳市福田区", "desc": "前台已代收签收"}], ensure_ascii=False)),
        Shipment(tracking_no="SF14889025511", order_id="QM-20261207-6519", carrier="顺丰标快", status="DELIVERED", current_location="广州市天河区", delay_hours=0, estimated_delivery="已签收", events_json=json.dumps([{"time": "12-07 15:00", "location": "广州天环广场店", "desc": "门店已发货"}, {"time": "12-09 11:18", "location": "广州市天河区", "desc": "本人已签收"}], ensure_ascii=False)),
        Shipment(tracking_no="SF14889029901", order_id="QM-20261209-5902", carrier="顺丰标快", status="DELIVERY_FAILED", current_location="杭州市西湖区文三路网点", delay_hours=12, estimated_delivery="需核对收货地址后重派", events_json=json.dumps([{"time": "12-09 17:30", "location": "杭州湖滨银泰店", "desc": "门店已打包发出"}, {"time": "今日 09:30", "location": "杭州市西湖区", "desc": "园区门卫暂不接收，收件人电话未接通"}], ensure_ascii=False)),
        Shipment(tracking_no="SF-GZ-88210492", order_id="QM-20261210-4920", carrier="顺丰同城闪送", status="IN_TRANSIT", current_location="广州市天河区天河路（骑手配送中）", delay_hours=0, estimated_delivery="预计 25 分钟内送达", events_json=json.dumps([{"time": "今日 10:15", "location": "广州天环广场店", "desc": "门店已完成打包交接骑手"}, {"time": "今日 10:28", "location": "天河区体育西路", "desc": "骑手正在前往珠江新城花城大道，距离 1.1 公里"}], ensure_ascii=False)),
    ]
    for s in shipments_data:
        if db.get(Shipment, s.tracking_no) is None:
            db.add(s)
            created["shipments"] += 1

    if db.query(Inventory).count() == 0:
        inventory_rows = [
            Inventory(sku="QMY-COAT01", product_name="双面羊绒中长款大衣（驼色）", warehouse="深圳海岸城旗舰店", available_qty=8, safety_stock=5, restock_eta="S/M/L 码现货齐全，支持 1 小时闪送", unit_price_usd=899.00),
            Inventory(sku="QMY-COAT01", product_name="双面羊绒中长款大衣（驼色）", warehouse="深圳万象天地店", available_qty=2, safety_stock=5, restock_eta="仅余 M 码 2 件，明日补货 20 件", unit_price_usd=899.00),
            Inventory(sku="QMY-COAT01", product_name="双面羊绒中长款大衣（驼色）", warehouse="广州天环广场店", available_qty=0, safety_stock=5, restock_eta="预计 12-13 调拨到店，可深圳顺丰次日达", unit_price_usd=899.00),
            Inventory(sku="QMY-COAT01", product_name="双面羊绒中长款大衣（驼色）", warehouse="杭州湖滨银泰店", available_qty=14, safety_stock=5, restock_eta="全尺码现货充足", unit_price_usd=899.00),
            Inventory(sku="QMY-HOOD02", product_name="新疆长绒棉加绒连帽卫衣（奶白色）", warehouse="深圳海岸城旗舰店", available_qty=45, safety_stock=15, restock_eta="S/M/L/XL 现货充足，支持团购直发", unit_price_usd=269.00),
            Inventory(sku="QMY-HOOD02", product_name="新疆长绒棉加绒连帽卫衣（奶白色）", warehouse="广州天环广场店", available_qty=32, safety_stock=15, restock_eta="全尺码现货充足", unit_price_usd=269.00),
            Inventory(sku="QMY-HOOD02", product_name="新疆长绒棉加绒连帽卫衣（奶白色）", warehouse="杭州湖滨银泰店", available_qty=68, safety_stock=20, restock_eta="现货充足（含团购备货）", unit_price_usd=269.00),
            Inventory(sku="QMY-SHIRT03", product_name="重磅真丝垂感衬衫（香槟象牙白）", warehouse="深圳海岸城旗舰店", available_qty=11, safety_stock=8, restock_eta="S/M/L 码现货充足", unit_price_usd=399.00),
            Inventory(sku="QMY-SHIRT03", product_name="重磅真丝垂感衬衫（香槟象牙白）", warehouse="杭州湖滨银泰店", available_qty=9, safety_stock=6, restock_eta="现货充足", unit_price_usd=399.00),
            Inventory(sku="QMY-JEANS04", product_name="高腰直筒微弹牛仔裤（复古蓝）", warehouse="深圳海岸城旗舰店", available_qty=26, safety_stock=10, restock_eta="全尺码现货充足", unit_price_usd=229.00),
            Inventory(sku="QMY-JEANS04", product_name="高腰直筒微弹牛仔裤（复古蓝）", warehouse="广州天环广场店", available_qty=18, safety_stock=10, restock_eta="全尺码现货充足", unit_price_usd=229.00),
            Inventory(sku="QMY-DOWN05", product_name="轻盈90白鸭绒短款羽绒服（燕麦浅灰）", warehouse="杭州湖滨银泰店", available_qty=22, safety_stock=8, restock_eta="全尺码现货充足", unit_price_usd=699.00),
            Inventory(sku="QMY-DOWN05", product_name="轻盈90白鸭绒短款羽绒服（燕麦浅灰）", warehouse="深圳万象天地店", available_qty=9, safety_stock=6, restock_eta="S/M/L 码现货", unit_price_usd=699.00),
            Inventory(sku="QMY-SCARF06", product_name="内蒙古纯羊绒礼盒围巾（暖燕麦色）", warehouse="深圳海岸城旗舰店", available_qty=35, safety_stock=10, restock_eta="含烫金礼盒现货", unit_price_usd=329.00),
            Inventory(sku="QMY-KNIT07", product_name="美利奴纯羊毛半高领打底衫", warehouse="深圳万象天地店", available_qty=19, safety_stock=10, restock_eta="柔雾米白全码现货", unit_price_usd=299.00),
            Inventory(sku="QMY-TRENCH08", product_name="防风防泼水英伦中长风衣", warehouse="深圳万象天地店", available_qty=7, safety_stock=6, restock_eta="M/L 码现货", unit_price_usd=599.00),
            Inventory(sku="QMY-TROUS09", product_name="高腰垂感微喇西装裤", warehouse="广州天环广场店", available_qty=24, safety_stock=10, restock_eta="全码现货", unit_price_usd=259.00),
            Inventory(sku="QMY-SKIRT10", product_name="重磅醋酸缎面鱼尾半身裙", warehouse="广州天环广场店", available_qty=12, safety_stock=8, restock_eta="S/M 码现货", unit_price_usd=349.00),
            Inventory(sku="QMY-CARDI11", product_name="法式绞花精纺羊毛开衫", warehouse="深圳海岸城旗舰店", available_qty=16, safety_stock=8, restock_eta="全码现货", unit_price_usd=429.00),
            Inventory(sku="QMY-TOTE12", product_name="头层植鞣牛皮通勤托特包", warehouse="深圳海岸城旗舰店", available_qty=5, safety_stock=5, restock_eta="库存偏紧，预计周末补货", unit_price_usd=569.00),
        ]
        db.add_all(inventory_rows)
        created["inventory"] = len(inventory_rows)

    sample_tickets = [
        AfterSalesTicket(ticket_id="TK-20261210-001", order_id="QM-20261206-7720", ticket_type="refund", priority="HIGH", status="PENDING_APPROVAL", risk_level="HIGH", requires_hitl=True, amount_usd=899.00, reason="林雨晴反馈双面羊绒大衣 L 码偏大，申请全额退款 ¥899（超 ¥300 风控线，待店长审批）"),
        AfterSalesTicket(ticket_id="TK-20261210-002", order_id="QM-20261207-6519", ticket_type="replacement", priority="LOW", status="RESOLVED", risk_level="LOW", requires_hitl=False, amount_usd=269.00, reason="周明轩申请加绒卫衣 L 码换 M 码（7 天内免费换尺码）", resolution_note="已核验吊牌完整且在 7 天内，广州天环店已安排顺丰上门免费换发 M 码。"),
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
