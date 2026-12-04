# 巨益 ADB 真实表结构（SKU对账/回传启用时必读，不要凭猜写列名）

> 2026-11-19 从 SKILL.md 下沉至此（L3 细节归 references）。
> 显式列名 SELECT+rename 在 core/db.py 三张映射表，与原影刀脚本逐位核对一致。

| 表 | 真实列 |
|---|---|
| `mid_jedz_datas`(22列) | id, bill_type, bill_date, bill_code, sku, qty, shop_code, shop_name, detail_id, order_code, delivery_status, refund_status, create_time, bill_amount, bill_time, bill_state, settlement_amount, category_name, order_time, refund_type, mall_type, bill_period |
| `AI_product_info`(9列) | sku, product_code(=款号), sku_name, category_name, year, season, brand_name, marked_price(=吊牌价), standard_cost(=标准成本单价) |
| `je_saleorders`(5列) | shop_name, shop_code, trade_no(=订单编号), order_date, sales_order_id |

关键事实：
- bill_type 仅 B2C配货单/退款单/B2C退换货通知单；
- settlement_amount 是 Decimal **元**（进匹配链转分 int）；
- bill_state=未对账/已对账；bill_period 存中文账期标签（`2026年06月-2026年06月`）；
- 单店半年 OMS 可达数十万行（只内存匹配不整表落地）；
- je_saleorders.trade_no 不唯一，本 skill 显式 ORDER BY 取最新 order_date（有意改进）；
- 凭据只走环境变量 RECON_ADB_HOST/PORT/USER/PASSWORD/DATABASE；
  账单整理完全不需要数据库，db_status 未连通是引导态不是故障。
