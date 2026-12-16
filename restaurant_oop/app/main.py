from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel, Field
from app.services.restaurant_service import RestaurantService
from app.exceptions import RestaurantError
from app.database import get_order_history, get_sales_summary

app = FastAPI(title="Restaurant Ordering & Back-office OOP System")
service = RestaurantService()


class AddItemRequest(BaseModel):
    table_number: int
    menu_id: int
    qty: int = Field(default=1, ge=1, le=50)
    note: str = Field(default="", max_length=120)
    extra_charge: float = Field(default=0.0, ge=0.0, le=1000.0)


class RoundEntry(BaseModel):
    menu_id: int
    qty: int = Field(default=1, ge=1, le=50)
    note: str = Field(default="", max_length=120)
    extra_charge: float = Field(default=0.0, ge=0.0, le=1000.0)


class SubmitRoundRequest(BaseModel):
    table_number: int
    items: list[RoundEntry] = Field(min_length=1)


class AdjustQtyRequest(BaseModel):
    table_number: int
    item_index: int
    delta: int


class DiscountRequest(BaseModel):
    table_number: int
    discount_type: str


class CheckoutRequest(BaseModel):
    table_number: int
    discount_type: str | None = None


@app.get("/api/state")
def get_state():
    return {
        "tables": [
            {"number": t.table_number, "occupied": t.is_occupied}
            for t in service.tables.values()
        ],
        "menu": [
            {
                "id": m.item_id,
                "details": m.get_details(),
                "price": m.calculate_price(),
                "type": m.__class__.__name__,
            }
            for m in service.menu.values()
        ],
        "orders": {
            str(t_num): {
                "order_id": o.order_id,
                "status": o.status.value,
                "discount_code": o.discount_strategy.code,
                "discount_label": o.discount_strategy.label,
                "items": [
                    {
                        "name": i.menu_item.get_details(),
                        "note": i.note,
                        "extra_charge": i.extra_charge,
                        "qty": i.quantity,
                        "unit_price": i.get_unit_price(),
                        "total": i.get_total(),
                    }
                    for i in o.items
                ],
                "subtotal": o.calculate_subtotal(),
                "final_total": o.calculate_final_total(),
            }
            for t_num, o in service.active_orders.items()
        },
        "history": get_order_history(),
        "summary": get_sales_summary(),
    }


@app.post("/api/order/add")
def add_item(req: AddItemRequest):
    try:
        service.add_item_to_table(
            req.table_number, req.menu_id, req.qty, req.note, req.extra_charge
        )
        return {"ok": True}
    except (RestaurantError, KeyError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/order/round")
def submit_round(req: SubmitRoundRequest):
    try:
        payload = [
            {
                "menu_id": x.menu_id,
                "qty": x.qty,
                "note": x.note,
                "extra_charge": x.extra_charge,
            }
            for x in req.items
        ]
        service.submit_round(req.table_number, payload)
        return {"ok": True}
    except (RestaurantError, KeyError) as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/order/item/qty")
def adjust_qty(req: AdjustQtyRequest):
    try:
        service.adjust_item_qty(req.table_number, req.item_index, req.delta)
        return {"ok": True}
    except RestaurantError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/order/discount")
def set_discount(req: DiscountRequest):
    try:
        service.apply_discount(req.table_number, req.discount_type)
        return {"ok": True}
    except RestaurantError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/order/next/{table_number}")
def next_step(table_number: int):
    try:
        service.next_order_step(table_number)
        return {"ok": True}
    except RestaurantError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/order/checkout")
def checkout_order(req: CheckoutRequest):
    try:
        service.checkout_order(req.table_number, req.discount_type)
        return {"ok": True}
    except RestaurantError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.post("/api/order/cancel/{table_number}")
def cancel_order(table_number: int):
    try:
        service.cancel_order(table_number)
        return {"ok": True}
    except RestaurantError as e:
        raise HTTPException(status_code=400, detail=str(e))


@app.get("/", response_class=HTMLResponse)
def table_order_view():
    return """
<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>สั่งอาหารที่โต๊ะ</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Thai:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --accent: #059669;
            --accent-hover: #047857;
            --accent-soft: #ECFDF5;
            --accent-border: #A7F3D0;
            --bg-page: #F8FAFC;
            --bg-card: #FFFFFF;
            --bg-subtle: #F1F5F9;
            --text-main: #0F172A;
            --text-muted: #64748B;
            --border: #E2E8F0;
            --amber-bg: #FEF3C7;
            --amber-text: #92400E;
            --danger-bg: #FEF2F2;
            --danger-text: #DC2626;
            --shadow-sm: 0 1px 3px rgba(15, 23, 42, 0.05), 0 1px 2px rgba(15, 23, 42, 0.03);
            --shadow-md: 0 8px 24px rgba(15, 23, 42, 0.07);
        }
        * { box-sizing: border-box; }
        body {
            font-family: "IBM Plex Sans Thai", system-ui, -apple-system, sans-serif;
            margin: 0;
            background: var(--bg-page);
            color: var(--text-main);
            font-size: 15px;
            padding-bottom: 108px;
            -webkit-font-smoothing: antialiased;
        }
        .num { font-variant-numeric: tabular-nums; }
        .header {
            background: linear-gradient(135deg, #065F46 0%, #059669 60%, #10B981 100%);
            color: #FFFFFF;
            position: sticky;
            top: 0;
            z-index: 30;
            box-shadow: 0 4px 16px rgba(5, 150, 105, 0.18);
        }
        .header-inner {
            max-width: 1380px;
            margin: 0 auto;
            padding: 16px 24px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
        }
        .brand-title { font-size: 22px; font-weight: 700; letter-spacing: -0.01em; }
        .brand-sub { font-size: 13.5px; color: rgba(255, 255, 255, 0.92); margin-top: 3px; }
        .nav-group { display: flex; gap: 10px; align-items: center; }
        .nav-pill {
            text-decoration: none;
            color: #FFFFFF;
            background: rgba(255, 255, 255, 0.14);
            padding: 9px 17px;
            border-radius: 11px;
            font-size: 14px;
            font-weight: 600;
            border: 1px solid rgba(255, 255, 255, 0.24);
            transition: all 0.15s ease;
        }
        .nav-pill:hover { background: rgba(255, 255, 255, 0.24); }
        .nav-pill.active {
            background: #FFFFFF;
            color: #065F46;
            border-color: #FFFFFF;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
        }
        .container {
            max-width: 1380px;
            margin: 22px auto;
            padding: 0 24px;
            display: grid;
            grid-template-columns: 1.25fr 0.95fr;
            gap: 22px;
        }
        @media (max-width: 960px) {
            .container { grid-template-columns: 1fr; padding: 0 16px; }
        }
        .card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 22px;
            box-shadow: var(--shadow-sm);
            margin-bottom: 18px;
        }
        .table-bar {
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 12px;
            background: var(--accent-soft);
            border: 1px solid var(--accent-border);
            padding: 13px 16px;
            border-radius: 14px;
            margin-bottom: 12px;
        }
        .table-grid {
            display: grid;
            grid-template-columns: repeat(6, 1fr);
            gap: 9px;
            margin-bottom: 18px;
        }
        @media (max-width: 640px) {
            .table-grid { grid-template-columns: repeat(3, 1fr); }
        }
        .t-btn {
            border: 1px solid var(--border);
            background: #FFFFFF;
            color: var(--text-main);
            border-radius: 12px;
            padding: 10px 8px;
            cursor: pointer;
            font-family: inherit;
            text-align: center;
            transition: all 0.15s;
        }
        .t-btn:hover { border-color: var(--accent); background: #FAFCFB; }
        .t-btn.selected {
            background: var(--accent);
            border-color: var(--accent);
            color: #FFFFFF;
            box-shadow: 0 3px 10px rgba(5, 150, 105, 0.24);
        }
        .t-num { font-size: 14px; font-weight: 700; display: block; }
        .t-state { font-size: 11.5px; opacity: 0.88; display: block; margin-top: 2px; }
        select, input[type="text"] {
            padding: 10px 13px;
            border-radius: 11px;
            border: 1px solid #CBD5E1;
            background: #FFFFFF;
            color: var(--text-main);
            font-size: 14px;
            font-family: inherit;
            transition: border-color 0.15s, box-shadow 0.15s;
        }
        select:focus, input[type="text"]:focus {
            outline: none;
            border-color: var(--accent);
            box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.14);
        }
        .mini-select {
            padding: 7px 11px;
            border-radius: 10px;
            font-size: 13px;
            background: var(--bg-page);
        }
        .egg-check {
            display: inline-flex;
            align-items: center;
            gap: 6px;
            font-size: 13px;
            font-weight: 600;
            color: #334155;
            background: var(--bg-page);
            border: 1px solid #CBD5E1;
            padding: 6px 11px;
            border-radius: 10px;
            cursor: pointer;
            user-select: none;
            transition: all 0.15s;
        }
        .egg-check:has(input:checked) {
            background: var(--accent-soft);
            border-color: var(--accent);
            color: #065F46;
        }
        .chip-row {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 11px;
        }
        .chip {
            border: 1px solid var(--border);
            background: var(--bg-page);
            color: #334155;
            padding: 6px 13px;
            border-radius: 999px;
            font-size: 13px;
            font-weight: 600;
            cursor: pointer;
            font-family: inherit;
            transition: all 0.15s;
        }
        .chip:hover {
            border-color: var(--accent);
            background: var(--accent-soft);
            color: #065F46;
        }
        .cat-tabs {
            display: flex;
            gap: 9px;
            margin: 18px 0 12px;
            border-bottom: 1px solid var(--border);
            padding-bottom: 12px;
        }
        .cat-btn {
            border: 1px solid transparent;
            background: var(--bg-subtle);
            color: #475569;
            padding: 8px 16px;
            border-radius: 999px;
            font-size: 13.5px;
            font-weight: 600;
            cursor: pointer;
            font-family: inherit;
            transition: all 0.15s;
        }
        .cat-btn:hover { background: #E2E8F0; color: var(--text-main); }
        .cat-btn.active {
            background: var(--accent);
            color: #FFFFFF;
            box-shadow: 0 2px 8px rgba(5, 150, 105, 0.25);
        }
        .menu-item {
            display: flex;
            justify-content: space-between;
            align-items: flex-start;
            gap: 16px;
            padding: 16px 8px;
            border-bottom: 1px solid #F1F5F9;
            transition: background-color 0.15s;
            border-radius: 12px;
        }
        .menu-item:hover { background: #FAFCFB; }
        .menu-item:last-child { border-bottom: none; }
        .menu-tag {
            display: inline-block;
            font-size: 12px;
            font-weight: 600;
            padding: 2px 10px;
            border-radius: 999px;
            background: var(--bg-subtle);
            color: #475569;
            margin-bottom: 5px;
        }
        .menu-name { font-size: 16.5px; font-weight: 700; color: var(--text-main); }
        .menu-price { font-size: 15px; font-weight: 700; color: var(--accent-hover); margin-top: 3px; }
        .opt-row {
            display: flex;
            flex-wrap: wrap;
            gap: 9px;
            align-items: center;
            margin-top: 10px;
        }
        .opt-label { font-size: 13px; color: var(--text-muted); font-weight: 600; }
        .btn-add {
            background: var(--accent);
            color: #FFFFFF;
            border: none;
            padding: 11px 18px;
            border-radius: 12px;
            font-weight: 700;
            font-size: 14px;
            cursor: pointer;
            font-family: inherit;
            white-space: nowrap;
            margin-top: 4px;
            box-shadow: 0 2px 6px rgba(5, 150, 105, 0.22);
            transition: all 0.15s;
        }
        .btn-add:hover { background: var(--accent-hover); transform: translateY(-1px); }
        .btn-add:active { transform: translateY(0); }
        .btn-outline {
            background: #FFFFFF;
            color: #334155;
            border: 1px solid #CBD5E1;
            padding: 7px 13px;
            border-radius: 10px;
            font-weight: 600;
            font-size: 13px;
            cursor: pointer;
            font-family: inherit;
            transition: all 0.15s;
        }
        .btn-outline:hover { background: var(--bg-page); border-color: #94A3B8; }
        .btn-del {
            background: var(--danger-bg);
            color: var(--danger-text);
            border: none;
            padding: 7px 12px;
            border-radius: 9px;
            font-weight: 600;
            font-size: 13px;
            cursor: pointer;
            font-family: inherit;
            transition: all 0.15s;
        }
        .btn-del:hover { background: #FEE2E2; }
        .note-badge {
            display: inline-block;
            background: var(--amber-bg);
            color: var(--amber-text);
            font-size: 12px;
            font-weight: 600;
            padding: 2px 10px;
            border-radius: 999px;
            margin-left: 4px;
        }
        .order-card {
            background: var(--bg-page);
            border: 1px solid var(--border);
            border-radius: 15px;
            padding: 16px;
        }
        .status-pill {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            background: var(--accent-soft);
            color: #065F46;
            border: 1px solid var(--accent-border);
        }
        .sticky-bar {
            position: fixed;
            left: 0;
            right: 0;
            bottom: 0;
            background: rgba(255, 255, 255, 0.97);
            backdrop-filter: blur(10px);
            border-top: 1px solid var(--border);
            box-shadow: var(--shadow-md);
            z-index: 40;
        }
        .sticky-inner {
            max-width: 1380px;
            margin: 0 auto;
            padding: 14px 24px;
            display: flex;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
        }
        .btn-submit {
            background: var(--accent);
            color: #FFFFFF;
            border: none;
            padding: 12px 24px;
            border-radius: 12px;
            font-size: 15px;
            font-weight: 700;
            cursor: pointer;
            font-family: inherit;
            box-shadow: 0 4px 12px rgba(5, 150, 105, 0.25);
            transition: all 0.15s;
        }
        .btn-submit:hover { background: var(--accent-hover); transform: translateY(-1px); }
        .toast {
            position: fixed;
            top: 80px;
            right: 24px;
            z-index: 60;
            background: #065F46;
            color: #FFFFFF;
            padding: 12px 18px;
            border-radius: 12px;
            font-size: 14px;
            font-weight: 600;
            box-shadow: 0 10px 24px rgba(6, 95, 70, 0.25);
            opacity: 0;
            transform: translateY(-8px);
            pointer-events: none;
            transition: all 0.2s ease;
        }
        .toast.show { opacity: 1; transform: translateY(0); }
        .toast.error { background: #991B1B; }
        .muted { color: var(--text-muted); font-size: 13.5px; }
        code {
            background: #FFFFFF;
            padding: 2px 8px;
            border-radius: 6px;
            border: 1px solid var(--accent-border);
            color: #065F46;
            font-size: 13px;
        }
    </style>
</head>
<body>
    <div id="toast" class="toast"></div>

    <header class="header">
        <div class="header-inner">
            <div>
                <div class="brand-title">สั่งอาหารที่โต๊ะ</div>
                <div class="brand-sub">สั่งเพิ่มได้หลายรอบ · ส่งเข้าครัวทันที · คิดเงินรวมทีเดียวตอนเช็กบิล</div>
            </div>
            <div class="nav-group">
                <a class="nav-pill active" href="/">สั่งอาหาร (/)</a>
                <a class="nav-pill" href="/backoffice">ครัว & แคชเชียร์ (/backoffice)</a>
            </div>
        </div>
    </header>

    <div class="container">
        <div>
            <div class="card">
                <div class="table-bar">
                    <div>
                        <label style="font-weight:700; font-size:15px; color:#065F46; margin-right:6px;">โต๊ะที่นั่ง:</label>
                        <select id="tableSelect"></select>
                    </div>
                    <span class="muted">ลิงก์โต๊ะ: <code id="tableLinkText">/?table=1</code></span>
                </div>
                <div id="tableQuickGrid" class="table-grid"></div>

                <label style="font-weight:600; font-size:14px; color:#334155;">คำขอพิเศษเพิ่มเติม (ถ้ามี):</label>
                <div style="display:flex; gap:8px; margin-top:7px;">
                    <input type="text" id="noteInput" placeholder="เช่น ไม่ใส่ผักชี, แยกน้ำ, ขอช้อนส้อมเพิ่ม" style="flex:1;">
                </div>
                <div class="chip-row">
                    <button type="button" class="chip" onclick="appendNote('ไม่ใส่ผักชี')">ไม่ใส่ผักชี</button>
                    <button type="button" class="chip" onclick="appendNote('หวานน้อย')">หวานน้อย</button>
                    <button type="button" class="chip" onclick="appendNote('หวาน 0%')">หวาน 0%</button>
                    <button type="button" class="chip" onclick="appendNote('แยกน้ำ')">แยกน้ำ</button>
                </div>

                <div class="cat-tabs">
                    <button type="button" class="cat-btn active" id="tab-ALL" onclick="setCategory('ALL')">ทั้งหมด</button>
                    <button type="button" class="cat-btn" id="tab-Food" onclick="setCategory('Food')">อาหารจานเดียว</button>
                    <button type="button" class="cat-btn" id="tab-Beverage" onclick="setCategory('Beverage')">เครื่องดื่ม</button>
                </div>

                <div id="menuList"></div>
            </div>
        </div>

        <div>
            <div class="card">
                <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:12px;">
                    <h3 style="margin:0; font-size:17px; font-weight:700;">ตะกร้ารอส่งเข้าครัวรอบนี้</h3>
                    <button type="button" class="btn-outline" onclick="clearCart()">ล้างทั้งหมด</button>
                </div>
                <div id="cartItems"></div>
            </div>

            <div class="card">
                <h3 style="margin:0 0 12px; font-size:17px; font-weight:700;">บิลที่เปิดอยู่ของโต๊ะนี้</h3>
                <div id="tableCurrentOrder"></div>
            </div>
        </div>
    </div>

    <div class="sticky-bar">
        <div class="sticky-inner">
            <div>
                <div style="font-size:13px; color:var(--text-muted);" id="stickyCount" class="num">ตะกร้า: 0 รายการ</div>
                <div style="font-size:19px; font-weight:700; color:var(--accent-hover);" id="stickyTotal" class="num">ยอดรอบนี้ 0.00 ฿</div>
            </div>
            <button type="button" class="btn-submit" onclick="submitCartRound()">ยืนยันส่งออเดอร์เข้าครัว</button>
        </div>
    </div>

    <script>
        let draftCart = [];
        let latestData = null;
        let activeCategory = 'ALL';
        let toastTimer = null;

        function showToast(msg, isError = false) {
            const el = document.getElementById('toast');
            if (!el) return;
            el.textContent = msg;
            el.classList.toggle('error', isError);
            el.classList.add('show');
            clearTimeout(toastTimer);
            toastTimer = setTimeout(() => el.classList.remove('show'), 2400);
        }

        function getInitialTable() {
            const p = new URLSearchParams(window.location.search);
            return p.get('table') || "1";
        }

        function selectTableNumber(num) {
            const sel = document.getElementById('tableSelect');
            if (!sel) return;
            sel.value = String(num);
            loadState();
        }

        function setCategory(cat) {
            activeCategory = cat;
            ['ALL', 'Food', 'Beverage'].forEach(k => {
                const btn = document.getElementById(`tab-${k}`);
                if (btn) btn.classList.toggle('active', k === cat);
            });
            renderMenu();
        }

        function appendNote(text) {
            const inp = document.getElementById('noteInput');
            const current = inp.value.trim();
            if (!current) {
                inp.value = text;
            } else if (!current.split(',').map(s => s.trim()).includes(text)) {
                inp.value = `${current}, ${text}`;
            }
        }

        function getOptionPayload(menuId, menuType) {
            const parts = [];
            let extraCharge = 0;

            const sizeEl = document.getElementById(`size-${menuId}`);
            if (sizeEl) {
                const sizeVal = sizeEl.value;
                const addVal = parseFloat(sizeEl.selectedOptions[0]?.dataset?.extra || "0") || 0;
                extraCharge += addVal;
                parts.push(`ขนาด: ${sizeVal}${addVal > 0 ? ` (+${addVal} ฿)` : ""}`);
            }

            if (menuType === 'Food') {
                const spicyEl = document.getElementById(`spicy-${menuId}`);
                if (spicyEl && spicyEl.value) parts.push(`เผ็ด${spicyEl.value}`);

                const eggEl = document.getElementById(`egg-${menuId}`);
                if (eggEl && eggEl.checked) {
                    const eggPrice = parseFloat(eggEl.dataset.extra || "15") || 15;
                    extraCharge += eggPrice;
                    parts.push(`+ ไข่ดาว (+${eggPrice} ฿)`);
                }
            }

            const extraNote = document.getElementById('noteInput').value.trim();
            if (extraNote) parts.push(extraNote);

            return { note: parts.join(' · '), extraCharge: extraCharge };
        }

        function addToCart(menuId, menuType) {
            const m = latestData.menu.find(x => x.id === menuId);
            const opt = getOptionPayload(menuId, menuType);
            const unitPrice = Number(m.price) + opt.extraCharge;
            const existing = draftCart.find(
                x => x.menu_id === menuId && x.note === opt.note && x.extra_charge === opt.extraCharge
            );
            if (existing) {
                existing.qty += 1;
            } else {
                draftCart.push({
                    menu_id: m.id,
                    name: m.details,
                    unit_price: unitPrice,
                    extra_charge: opt.extraCharge,
                    qty: 1,
                    note: opt.note
                });
            }
            document.getElementById('noteInput').value = "";
            renderCart();
            showToast(`เพิ่ม "${m.details}" ลงตะกร้าแล้ว`);
        }

        function removeFromCart(idx) {
            draftCart.splice(idx, 1);
            renderCart();
        }

        function clearCart() {
            draftCart = [];
            renderCart();
            showToast("ล้างรายการในตะกร้าแล้ว");
        }

        function renderCart() {
            const el = document.getElementById('cartItems');
            const totalQty = draftCart.reduce((acc, item) => acc + item.qty, 0);
            const sum = draftCart.reduce((acc, item) => acc + item.unit_price * item.qty, 0);

            document.getElementById('stickyCount').textContent = `ตะกร้า: ${totalQty} รายการ`;
            document.getElementById('stickyTotal').textContent = `ยอดรอบนี้ ${sum.toFixed(2)} ฿`;

            if (draftCart.length === 0) {
                el.innerHTML = "<div class='muted'>ยังไม่ได้เลือกเมนู กดปุ่ม + เพิ่มเมนูได้เลยครับ</div>";
                return;
            }
            el.innerHTML = draftCart.map((item, idx) => `
                <div style="display:flex; justify-content:space-between; align-items:center; gap:10px; padding:10px 0; border-bottom:1px solid #F1F5F9;">
                    <div>
                        <div style="font-weight:700; font-size:15px;">${item.name} x${item.qty}</div>
                        <div class="muted num">${(item.unit_price * item.qty).toFixed(2)} ฿ ${item.note ? `<span class="note-badge">${item.note}</span>` : ""}</div>
                    </div>
                    <button type="button" class="btn-del" onclick="removeFromCart(${idx})">ลบ</button>
                </div>
            `).join('') + `<div style="margin-top:12px; font-weight:700; font-size:15px; text-align:right;" class="num">รวมรอบนี้: ${sum.toFixed(2)} ฿</div>`;
        }

        function renderMenu() {
            if (!latestData) return;
            const list = activeCategory === 'ALL'
                ? latestData.menu
                : latestData.menu.filter(m => m.type === activeCategory);

            document.getElementById('menuList').innerHTML = list.map(m => {
                const isBev = m.type === 'Beverage';
                const catLabel = isBev ? 'เครื่องดื่ม' : 'อาหารจานเดียว';
                const sizeOptions = isBev
                    ? `<option value="แก้วปกติ" data-extra="0">แก้วปกติ (+0 ฿)</option><option value="แก้วใหญ่" data-extra="10">แก้วใหญ่ (+10 ฿)</option>`
                    : `<option value="ธรรมดา" data-extra="0">ธรรมดา (+0 ฿)</option><option value="พิเศษ" data-extra="15">พิเศษ (+15 ฿)</option>`;

                const foodControls = !isBev ? `
                    <span class="opt-label">ความเผ็ด:</span>
                    <select id="spicy-${m.id}" class="mini-select">
                        <option value="ปกติ">ปกติ</option>
                        <option value="ไม่เผ็ด">ไม่เผ็ด</option>
                        <option value="น้อย">น้อย</option>
                        <option value="กลาง">กลาง</option>
                        <option value="มาก">มาก</option>
                    </select>
                    <label class="egg-check">
                        <input type="checkbox" id="egg-${m.id}" data-extra="15">
                        + ไข่ดาว (+15 ฿)
                    </label>
                ` : "";

                return `
                    <div class="menu-item">
                        <div style="flex:1;">
                            <span class="menu-tag">${catLabel}</span>
                            <div class="menu-name">${m.details}</div>
                            <div class="menu-price num">ราคาฐาน ${Number(m.price).toFixed(2)} ฿</div>
                            <div class="opt-row">
                                <span class="opt-label">ขนาด:</span>
                                <select id="size-${m.id}" class="mini-select">${sizeOptions}</select>
                                ${foodControls}
                            </div>
                        </div>
                        <button type="button" class="btn-add" onclick="addToCart(${m.id}, '${m.type}')">+ เพิ่ม</button>
                    </div>
                `;
            }).join('');
        }

        async function submitCartRound() {
            if (draftCart.length === 0) {
                showToast("กรุณาเลือกเมนูก่อนส่งเข้าครัว", true);
                return;
            }
            const tableNumber = parseInt(document.getElementById('tableSelect').value);
            const res = await fetch('/api/order/round', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({
                    table_number: tableNumber,
                    items: draftCart.map(x => ({
                        menu_id: x.menu_id,
                        qty: x.qty,
                        note: x.note,
                        extra_charge: x.extra_charge
                    }))
                })
            });
            if (!res.ok) {
                showToast((await res.json()).detail, true);
                return;
            }
            draftCart = [];
            renderCart();
            await loadState();
            showToast(`ส่งออเดอร์โต๊ะ ${tableNumber} เข้าครัวเรียบร้อย`);
        }

        async function loadState() {
            const res = await fetch('/api/state');
            const data = await res.json();
            latestData = data;

            const sel = document.getElementById('tableSelect');
            const chosen = sel.value || getInitialTable();
            sel.innerHTML = data.tables.map(t =>
                `<option value="${t.number}">โต๊ะ ${t.number} (${t.occupied ? 'กำลังใช้งาน' : 'ว่าง'})</option>`
            ).join('');
            sel.value = data.tables.some(t => String(t.number) === String(chosen)) ? chosen : "1";

            const tNum = sel.value;
            const linkEl = document.getElementById('tableLinkText');
            if (linkEl) linkEl.textContent = `/?table=${tNum}`;

            const gridEl = document.getElementById('tableQuickGrid');
            if (gridEl) {
                gridEl.innerHTML = data.tables.map(t => {
                    const isSel = String(t.number) === String(tNum);
                    return `
                        <button type="button" class="t-btn ${isSel ? 'selected' : ''}" onclick="selectTableNumber(${t.number})">
                            <span class="t-num">โต๊ะ ${t.number}</span>
                            <span class="t-state">${t.occupied ? 'มีบิล' : 'ว่าง'}</span>
                        </button>
                    `;
                }).join('');
            }

            renderMenu();

            const order = data.orders[tNum];
            const box = document.getElementById('tableCurrentOrder');
            if (!order) {
                box.innerHTML = `<div class='muted'>โต๊ะ ${tNum} ยังไม่มีรายการที่ส่งเข้าครัว</div>`;
            } else {
                const itemsHtml = order.items.map(i => `
                    <li style="margin-bottom:8px;" class="num">
                        <b>${i.name}</b> x${i.qty} = <b>${Number(i.total).toFixed(2)} ฿</b>
                        ${i.note ? `<span class="note-badge">${i.note}</span>` : ""}
                    </li>
                `).join('');
                box.innerHTML = `
                    <div class="order-card">
                        <div style="display:flex; justify-content:space-between; align-items:center;">
                            <b style="font-size:15px;">บิล #${order.order_id} · โต๊ะ ${tNum}</b>
                            <span class="status-pill">${order.status}</span>
                        </div>
                        <ul style="padding-left:20px; margin:11px 0;">${itemsHtml}</ul>
                        <div class="muted num">ยอดรวมสะสมรอคิดเงิน: <b style="color:var(--text-main);">${Number(order.final_total).toFixed(2)} ฿</b> (${order.discount_label})</div>
                    </div>
                `;
            }
        }

        document.addEventListener('change', (e) => {
            if (e.target && e.target.id === 'tableSelect') loadState();
        });

        renderCart();
        loadState();
    </script>
</body>
</html>
    """


@app.get("/backoffice", response_class=HTMLResponse)
def backoffice_view():
    return """
<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ครัว & แคชเชียร์หลังบ้าน</title>
    <link rel="preconnect" href="https://fonts.googleapis.com">
    <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
    <link href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Thai:wght@400;500;600;700&display=swap" rel="stylesheet">
    <style>
        :root {
            --accent: #059669;
            --accent-hover: #047857;
            --accent-soft: #ECFDF5;
            --accent-border: #A7F3D0;
            --bg-page: #F8FAFC;
            --bg-card: #FFFFFF;
            --bg-subtle: #F1F5F9;
            --text-main: #0F172A;
            --text-muted: #64748B;
            --border: #E2E8F0;
            --amber-bg: #FEF3C7;
            --amber-text: #92400E;
            --danger-bg: #FEF2F2;
            --danger-text: #DC2626;
            --shadow-sm: 0 1px 3px rgba(15, 23, 42, 0.05), 0 1px 2px rgba(15, 23, 42, 0.03);
        }
        * { box-sizing: border-box; }
        body {
            font-family: "IBM Plex Sans Thai", system-ui, -apple-system, sans-serif;
            margin: 0;
            background: var(--bg-page);
            color: var(--text-main);
            font-size: 15px;
            padding-bottom: 52px;
            -webkit-font-smoothing: antialiased;
        }
        .num { font-variant-numeric: tabular-nums; }
        .header {
            background: linear-gradient(135deg, #065F46 0%, #059669 60%, #10B981 100%);
            color: #FFFFFF;
            position: sticky;
            top: 0;
            z-index: 30;
            box-shadow: 0 4px 16px rgba(5, 150, 105, 0.18);
        }
        .header-inner {
            max-width: 1380px;
            margin: 0 auto;
            padding: 16px 24px;
            display: flex;
            flex-wrap: wrap;
            justify-content: space-between;
            align-items: center;
            gap: 14px;
        }
        .brand-title { font-size: 22px; font-weight: 700; letter-spacing: -0.01em; }
        .brand-sub { font-size: 13.5px; color: rgba(255, 255, 255, 0.92); margin-top: 3px; }
        .nav-pill {
            text-decoration: none;
            color: #FFFFFF;
            background: rgba(255, 255, 255, 0.14);
            padding: 9px 17px;
            border-radius: 11px;
            font-size: 14px;
            font-weight: 600;
            border: 1px solid rgba(255, 255, 255, 0.24);
            margin-left: 6px;
            transition: all 0.15s;
        }
        .nav-pill:hover { background: rgba(255, 255, 255, 0.24); }
        .nav-pill.active {
            background: #FFFFFF;
            color: #065F46;
            border-color: #FFFFFF;
            box-shadow: 0 2px 8px rgba(0, 0, 0, 0.08);
        }
        .container {
            max-width: 1380px;
            margin: 22px auto;
            padding: 0 24px;
        }
        @media (max-width: 960px) {
            .container { padding: 0 16px; }
        }
        .card {
            background: var(--bg-card);
            border: 1px solid var(--border);
            border-radius: 18px;
            padding: 22px;
            box-shadow: var(--shadow-sm);
            margin-bottom: 18px;
        }
        .stats {
            display: grid;
            grid-template-columns: repeat(3, 1fr);
            gap: 16px;
        }
        @media (max-width: 680px) { .stats { grid-template-columns: 1fr; } }
        .stat {
            background: var(--bg-page);
            border: 1px solid var(--border);
            padding: 16px 18px;
            border-radius: 14px;
        }
        .stat-num {
            font-size: 24px;
            font-weight: 700;
            margin-top: 5px;
            color: var(--accent-hover);
        }
        .grid {
            display: grid;
            grid-template-columns: 1.25fr 0.95fr;
            gap: 22px;
        }
        @media (max-width: 960px) { .grid { grid-template-columns: 1fr; } }
        .order-card {
            background: var(--bg-page);
            border: 1px solid var(--border);
            border-radius: 16px;
            padding: 18px;
            margin-bottom: 16px;
        }
        .bill-box {
            background: #FFFFFF;
            border: 1px dashed #CBD5E1;
            border-radius: 12px;
            padding: 13px 16px;
            margin-top: 12px;
            font-size: 14px;
        }
        .bill-row {
            display: flex;
            justify-content: space-between;
            margin: 5px 0;
        }
        .bill-total {
            border-top: 1px solid var(--border);
            padding-top: 8px;
            margin-top: 8px;
            font-size: 16.5px;
            font-weight: 700;
            color: var(--accent-hover);
        }
        .quick-cash {
            display: flex;
            flex-wrap: wrap;
            gap: 8px;
            margin-top: 10px;
        }
        .q-btn {
            background: var(--bg-subtle);
            color: #1E293B;
            border: 1px solid #CBD5E1;
            padding: 6px 12px;
            border-radius: 9px;
            font-size: 13px;
            font-weight: 600;
        }
        .q-btn:hover { background: var(--accent-soft); border-color: var(--accent); color: #065F46; }
        .controls-row {
            display: flex;
            flex-wrap: wrap;
            gap: 9px;
            align-items: center;
            margin-top: 12px;
        }
        button {
            padding: 9px 15px;
            border: none;
            border-radius: 11px;
            cursor: pointer;
            background: var(--accent);
            color: #FFFFFF;
            font-weight: 600;
            font-size: 14px;
            font-family: inherit;
            transition: all 0.15s;
        }
        button:hover { background: var(--accent-hover); }
        .btn-gray {
            background: var(--bg-subtle);
            color: #1E293B;
            padding: 5px 11px;
            border: 1px solid #CBD5E1;
            font-size: 13px;
        }
        .btn-gray:hover { background: #E2E8F0; }
        .btn-red {
            background: var(--danger-bg);
            color: var(--danger-text);
            border: 1px solid #FECACA;
        }
        .btn-red:hover { background: #FEE2E2; }
        select, input {
            padding: 9px 13px;
            border-radius: 11px;
            border: 1px solid #CBD5E1;
            background: #FFFFFF;
            color: var(--text-main);
            font-size: 14px;
            font-family: inherit;
        }
        select:focus, input:focus {
            outline: none;
            border-color: var(--accent);
            box-shadow: 0 0 0 3px rgba(5, 150, 105, 0.14);
        }
        .status-pill {
            display: inline-block;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 12px;
            font-weight: 700;
            background: var(--accent-soft);
            color: #065F46;
            border: 1px solid var(--accent-border);
        }
        .note-badge {
            display: inline-block;
            background: var(--amber-bg);
            color: var(--amber-text);
            font-size: 12px;
            font-weight: 600;
            padding: 2px 10px;
            border-radius: 999px;
            margin-left: 4px;
        }
        .hist-item {
            font-size: 14.5px;
            border-bottom: 1px solid #F1F5F9;
            padding: 12px 0;
        }
        .hist-detail {
            display: none;
            background: var(--bg-page);
            border-radius: 11px;
            padding: 10px 14px;
            margin-top: 8px;
            font-size: 13.5px;
            color: #334155;
        }
        .hist-detail.open { display: block; }
        .toast {
            position: fixed;
            top: 80px;
            right: 24px;
            z-index: 60;
            background: #065F46;
            color: #FFFFFF;
            padding: 12px 18px;
            border-radius: 12px;
            font-size: 14px;
            font-weight: 600;
            box-shadow: 0 10px 24px rgba(6, 95, 70, 0.25);
            opacity: 0;
            transform: translateY(-8px);
            pointer-events: none;
            transition: all 0.2s ease;
        }
        .toast.show { opacity: 1; transform: translateY(0); }
        .toast.error { background: #991B1B; }
        .muted { color: var(--text-muted); font-size: 13.5px; }
    </style>
</head>
<body>
    <div id="toast" class="toast"></div>

    <header class="header">
        <div class="header-inner">
            <div>
                <div class="brand-title">ครัว & แคชเชียร์หลังบ้าน</div>
                <div class="brand-sub">อัปเดตคิวครัว · เลือกส่วนลด · รับเงิน/ทอนเงิน · สรุปยอดขาย</div>
            </div>
            <div>
                <a class="nav-pill" href="/">สั่งอาหาร (/)</a>
                <a class="nav-pill active" href="/backoffice">ครัว & แคชเชียร์ (/backoffice)</a>
            </div>
        </div>
    </header>

    <div class="container">
        <div class="card">
            <h3 style="margin:0 0 14px; font-size:17px; font-weight:700;">สรุปยอดขายจากบิลที่ปิดแล้ว</h3>
            <div id="summaryBox" class="stats"></div>
        </div>

        <div class="grid">
            <div class="card">
                <h3 style="margin:0 0 14px; font-size:17px; font-weight:700;">คิวออเดอร์ที่เปิดอยู่</h3>
                <div id="boActiveOrders"></div>
            </div>
            <div class="card">
                <h3 style="margin:0 0 14px; font-size:17px; font-weight:700;">ประวัติบิลที่ปิดแล้ว</h3>
                <div id="boHistoryList"></div>
            </div>
        </div>
    </div>

    <script>
        let toastTimer = null;

        function showToast(msg, isError = false) {
            const el = document.getElementById('toast');
            if (!el) return;
            el.textContent = msg;
            el.classList.toggle('error', isError);
            el.classList.add('show');
            clearTimeout(toastTimer);
            toastTimer = setTimeout(() => el.classList.remove('show'), 2400);
        }

        function setQuickCash(tNum, amount, finalTotal) {
            const inp = document.getElementById(`cash-${tNum}`);
            if (!inp) return;
            inp.value = amount === 'exact' ? Number(finalTotal).toFixed(2) : Number(amount).toFixed(2);
            updateChange(tNum, finalTotal);
        }

        function toggleHistoryDetail(idx) {
            const el = document.getElementById(`hist-det-${idx}`);
            if (el) el.classList.toggle('open');
        }

        function updateChange(tNum, finalTotal) {
            const inp = document.getElementById(`cash-${tNum}`);
            const out = document.getElementById(`change-${tNum}`);
            if (!inp || !out) return;
            const cash = parseFloat(inp.value);
            if (isNaN(cash)) {
                out.textContent = "เงินทอน: -";
                return;
            }
            const diff = cash - finalTotal;
            out.textContent = diff >= 0
                ? `เงินทอน: ${diff.toFixed(2)} ฿`
                : `รับเงินขาดอีก: ${Math.abs(diff).toFixed(2)} ฿`;
        }

        async function loadBackoffice() {
            const res = await fetch('/api/state');
            const data = await res.json();
            const s = data.summary || { paid_count: 0, total_discount: 0, net_sales: 0 };

            document.getElementById('summaryBox').innerHTML = `
                <div class="stat"><div class="muted">บิลที่ปิดแล้ว</div><div class="stat-num num">${s.paid_count} บิล</div></div>
                <div class="stat"><div class="muted">ส่วนลดรวม</div><div class="stat-num num">${Number(s.total_discount).toFixed(2)} ฿</div></div>
                <div class="stat"><div class="muted">ยอดขายสุทธิ</div><div class="stat-num num">${Number(s.net_sales).toFixed(2)} ฿</div></div>
            `;

            const ordersDiv = document.getElementById('boActiveOrders');
            const keys = Object.keys(data.orders);
            if (keys.length === 0) {
                ordersDiv.innerHTML = "<p class='muted'>ไม่มีออเดอร์กำลังทำงาน</p>";
            } else {
                ordersDiv.innerHTML = keys.map(tNum => {
                    const o = data.orders[tNum];
                    const sub = Number(o.subtotal);
                    const fin = Number(o.final_total);
                    const discAmt = Math.max(0, sub - fin);
                    const nextBtn = o.status === 'PENDING'
                        ? `<button type="button" onclick="boNext(${tNum})">ครัวรับคิว → กำลังทำ</button>`
                        : (o.status === 'COOKING'
                            ? `<button type="button" onclick="boNext(${tNum})">ทำเสร็จ → เสิร์ฟแล้ว</button>`
                            : `<span class="status-pill">เสิร์ฟครบแล้ว รอเช็กบิล</span>`);

                    const itemsHtml = o.items.map((i, idx) => `
                        <li style="margin-bottom:8px;" class="num">
                            <b>${i.name}</b> x${i.qty} = <b>${Number(i.total).toFixed(2)} ฿</b>
                            ${i.note ? `<span class="note-badge">${i.note}</span>` : ""}
                            <button type="button" class="btn-gray" onclick="boAdjustQty(${tNum}, ${idx}, -1)">-</button>
                            <button type="button" class="btn-gray" onclick="boAdjustQty(${tNum}, ${idx}, 1)">+</button>
                        </li>
                    `).join('');

                    return `
                        <div class="order-card">
                            <div style="display:flex; justify-content:space-between; align-items:center;">
                                <b style="font-size:15.5px;">โต๊ะ ${tNum} · บิล #${o.order_id} <span class="status-pill">${o.status}</span></b>
                                <button type="button" class="btn-red" onclick="boCancel(${tNum})">ยกเลิกบิล</button>
                            </div>
                            <ul style="padding-left:20px; margin:11px 0;">${itemsHtml}</ul>
                            <div class="bill-box num">
                                <div class="bill-row"><span>ยอดก่อนลด</span><span>${sub.toFixed(2)} ฿</span></div>
                                <div class="bill-row"><span>ส่วนลด (${o.discount_label})</span><span>-${discAmt.toFixed(2)} ฿</span></div>
                                <div class="bill-row bill-total"><span>ยอดสุทธิที่ต้องชำระ</span><span>${fin.toFixed(2)} ฿</span></div>
                            </div>
                            <div class="controls-row">
                                <select id="bo-disc-${tNum}" onchange="boDiscount(${tNum}, this.value)">
                                    <option value="none" ${o.discount_code === 'none' ? 'selected' : ''}>ไม่ลดราคา</option>
                                    <option value="member" ${o.discount_code === 'member' ? 'selected' : ''}>สมาชิก ลด 10%</option>
                                    <option value="promo50" ${o.discount_code === 'promo50' ? 'selected' : ''}>ครบ 300 ลด 50 บาท</option>
                                </select>
                                ${nextBtn}
                            </div>
                            <div class="quick-cash num">
                                <button type="button" class="q-btn" onclick="setQuickCash(${tNum}, 'exact', ${fin})">พอดี</button>
                                <button type="button" class="q-btn" onclick="setQuickCash(${tNum}, 100, ${fin})">100</button>
                                <button type="button" class="q-btn" onclick="setQuickCash(${tNum}, 500, ${fin})">500</button>
                                <button type="button" class="q-btn" onclick="setQuickCash(${tNum}, 1000, ${fin})">1,000</button>
                            </div>
                            <div class="controls-row num">
                                <input id="cash-${tNum}" type="number" step="0.01" placeholder="รับเงินสด (บาท)" style="width:155px;" oninput="updateChange(${tNum}, ${fin})">
                                <span id="change-${tNum}" class="muted">เงินทอน: -</span>
                                <button type="button" onclick="boCheckout(${tNum})">เช็กบิล / ปิดโต๊ะ</button>
                            </div>
                        </div>
                    `;
                }).join('');
            }

            const hist = data.history || [];
            document.getElementById('boHistoryList').innerHTML = hist.map((h, idx) => {
                const detailLines = (h.items || []).map(it =>
                    `<div>• ${it.name} x${it.qty} (${Number(it.total).toFixed(2)} ฿)${it.note ? ` — ${it.note}` : ""}</div>`
                ).join('') || "<div>ไม่มีรายละเอียดรายการ</div>";
                return `
                    <div class="hist-item num">
                        <div style="display:flex; justify-content:space-between; align-items:center; gap:8px;">
                            <div>
                                <b>บิล #${h.order_id}</b> (โต๊ะ ${h.table_number}) — <b>${Number(h.final_total).toFixed(2)} ฿</b>
                                <span class="muted">(${h.discount_label})</span>
                            </div>
                            <button type="button" class="btn-gray" onclick="toggleHistoryDetail(${idx})">รายการ</button>
                        </div>
                        <div id="hist-det-${idx}" class="hist-detail">${detailLines}</div>
                    </div>
                `;
            }).join('') || "<p class='muted'>ยังไม่มีประวัติ</p>";
        }

        async function boAdjustQty(tableNumber, itemIndex, delta) {
            const res = await fetch('/api/order/item/qty', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({table_number: tableNumber, item_index: itemIndex, delta: delta})
            });
            if (!res.ok) { showToast((await res.json()).detail, true); return; }
            loadBackoffice();
            showToast("อัปเดตจำนวนรายการแล้ว");
        }

        async function boDiscount(tableNumber, discountType) {
            const res = await fetch('/api/order/discount', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({table_number: tableNumber, discount_type: discountType})
            });
            if (!res.ok) { showToast((await res.json()).detail, true); return; }
            loadBackoffice();
            showToast("อัปเดตส่วนลดบิลแล้ว");
        }

        async function boNext(tableNumber) {
            const res = await fetch(`/api/order/next/${tableNumber}`, {method: 'POST'});
            if (!res.ok) { showToast((await res.json()).detail, true); return; }
            loadBackoffice();
            showToast(`อัปเดตสถานะคิวโต๊ะ ${tableNumber} แล้ว`);
        }

        async function boCheckout(tableNumber) {
            const sel = document.getElementById(`bo-disc-${tableNumber}`);
            const discountType = sel ? sel.value : null;
            const res = await fetch('/api/order/checkout', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({table_number: tableNumber, discount_type: discountType})
            });
            if (!res.ok) { showToast((await res.json()).detail, true); return; }
            loadBackoffice();
            showToast(`ปิดบิลโต๊ะ ${tableNumber} เรียบร้อย`);
        }

        async function boCancel(tableNumber) {
            const res = await fetch(`/api/order/cancel/${tableNumber}`, {method: 'POST'});
            if (!res.ok) { showToast((await res.json()).detail, true); return; }
            loadBackoffice();
            showToast(`ยกเลิกบิลโต๊ะ ${tableNumber} แล้ว`);
        }

        loadBackoffice();
    </script>
</body>
</html>
    """
