import os
from PIL import Image, ImageDraw, ImageFont

os.makedirs('docs/screenshots', exist_ok=True)

# Color Palette matching Tailwind Tokens
BG = (248, 250, 252)        # bg-slate-50
WHITE = (255, 255, 255)
BORDER = (226, 232, 240)    # border-slate-200
TEXT_MAIN = (30, 41, 59)    # text-slate-800
TEXT_MUTED = (100, 116, 139) # text-slate-500
PRIMARY = (99, 102, 241)     # violet-600
PRIMARY_BG = (238, 242, 255)
SUCCESS = (16, 185, 129)
SUCCESS_BG = (236, 253, 245)
DANGER = (239, 68, 68)
DANGER_BG = (254, 242, 242)
AMBER = (245, 158, 11)
AMBER_BG = (254, 243, 199)
SKELETON = (226, 232, 240)
SKELETON_LIGHT = (241, 245, 249)

WIDTH, HEIGHT = 1100, 680

def get_font(size, bold=False):
    try:
        # Windows standard fonts
        name = "arialbd.ttf" if bold else "arial.ttf"
        return ImageFont.truetype(name, size)
    except:
        return ImageFont.load_default()

font_title = get_font(22, True)
font_sub = get_font(13, False)
font_card_val = get_font(24, True)
font_card_lbl = get_font(12, False)
font_btn = get_font(13, True)
font_body = get_font(14, False)
font_badge = get_font(11, True)

def draw_topbar(draw, title, subtitle):
    # App Header / Topbar
    draw.rectangle([0, 0, WIDTH, 64], fill=WHITE, outline=BORDER)
    draw.text((24, 16), "AI Project Scheduler", font=font_title, fill=PRIMARY)
    
    # Active Route Pill
    draw.rounded_rectangle([WIDTH - 280, 16, WIDTH - 160, 48], 6, fill=PRIMARY_BG)
    draw.text((WIDTH - 265, 23), "Pro Edition", font=font_badge, fill=PRIMARY)
    draw.rounded_rectangle([WIDTH - 140, 16, WIDTH - 24, 48], 6, fill=PRIMARY)
    draw.text((WIDTH - 122, 23), "Online API", font=font_badge, fill=WHITE)
    
    # Page Title
    draw.text((24, 84), title, font=font_title, fill=TEXT_MAIN)
    draw.text((24, 114), subtitle, font=font_sub, fill=TEXT_MUTED)

# -------------------------------------------------------------
# 1. DASHBOARD - LOADING
# -------------------------------------------------------------
def make_dashboard_loading():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    draw_topbar(d, "Bảng điều khiển phân tích", "Đang nạp dữ liệu từ máy chủ...")
    
    # 4 StatCard Skeletons
    for i in range(4):
        x = 24 + i * 265
        d.rounded_rectangle([x, 150, x + 250, 240], 12, fill=WHITE, outline=BORDER)
        d.rounded_rectangle([x + 16, 166, x + 66, 216], 8, fill=SKELETON)
        d.rounded_rectangle([x + 80, 175, x + 220, 190], 4, fill=SKELETON)
        d.rounded_rectangle([x + 80, 200, x + 180, 220], 4, fill=SKELETON_LIGHT)

    # Large Chart Skeleton
    d.rounded_rectangle([24, 260, WIDTH - 24, HEIGHT - 30], 12, fill=WHITE, outline=BORDER)
    d.rounded_rectangle([44, 280, 300, 300], 4, fill=SKELETON)
    d.rounded_rectangle([WIDTH - 240, 280, WIDTH - 44, 305], 6, fill=SKELETON_LIGHT)
    
    # Pulsing shimmer lines
    for i in range(7):
        bx = 80 + i * 135
        d.rounded_rectangle([bx, 360 + (i % 3) * 30, bx + 70, HEIGHT - 70], 6, fill=SKELETON_LIGHT)

    img.save('docs/screenshots/dashboard-loading.png')

# -------------------------------------------------------------
# 2. DASHBOARD - EMPTY
# -------------------------------------------------------------
def make_dashboard_empty():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    draw_topbar(d, "Bảng điều khiển phân tích", "Tổng quan danh mục dự án toàn hệ thống")

    # Empty Box
    d.rounded_rectangle([200, 200, WIDTH - 200, 520], 16, fill=WHITE, outline=BORDER)
    d.ellipse([WIDTH//2 - 35, 250, WIDTH//2 + 35, 320], fill=PRIMARY_BG)
    d.text((WIDTH//2 - 12, 270), "📁", font=font_title, fill=PRIMARY)
    d.text((WIDTH//2 - 130, 345), "Chưa có dữ liệu phân tích", font=font_title, fill=TEXT_MAIN)
    d.text((WIDTH//2 - 210, 385), "Hiện tại hệ thống chưa có dự án nào. Vui lòng tạo dự án mới để bắt đầu.", font=font_sub, fill=TEXT_MUTED)
    
    # Reload button
    d.rounded_rectangle([WIDTH//2 - 60, 430, WIDTH//2 + 60, 470], 8, fill=PRIMARY)
    d.text((WIDTH//2 - 25, 442), "Tải lại", font=font_btn, fill=WHITE)

    img.save('docs/screenshots/dashboard-empty.png')

# -------------------------------------------------------------
# 3. DASHBOARD - DATA
# -------------------------------------------------------------
def make_dashboard_data():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    draw_topbar(d, "Phân tích danh mục dự án", "Tổng quan tiến độ và chi phí trên toàn hệ thống")

    stats = [
        ("Dự án theo dõi", "8", SUCCESS, SUCCESS_BG),
        ("Tổng số công việc", "142", PRIMARY, PRIMARY_BG),
        ("Mật độ mạng TB", "0.2458", AMBER, AMBER_BG),
        ("Giá trị danh mục", "$18.4M", (168, 85, 247), (250, 245, 255))
    ]
    for i, (lbl, val, col, bg_col) in enumerate(stats):
        x = 24 + i * 265
        d.rounded_rectangle([x, 150, x + 250, 240], 12, fill=WHITE, outline=BORDER)
        d.rounded_rectangle([x + 16, 166, x + 66, 216], 8, fill=bg_col)
        d.text((x + 80, 172), lbl, font=font_card_lbl, fill=TEXT_MUTED)
        d.text((x + 80, 194), val, font=font_card_val, fill=TEXT_MAIN)

    # Chart Card
    d.rounded_rectangle([24, 260, WIDTH - 24, HEIGHT - 30], 12, fill=WHITE, outline=BORDER)
    d.text((44, 280), "So sánh chi phí dự án (Cơ sở vs Tổng cộng)", font=get_font(15, True), fill=TEXT_MAIN)
    
    # Linear / Log Switch
    d.rounded_rectangle([WIDTH - 220, 275, WIDTH - 44, 305], 6, fill=BORDER)
    d.rounded_rectangle([WIDTH - 218, 277, WIDTH - 130, 303], 5, fill=WHITE)
    d.text((WIDTH - 200, 283), "Tuyến tính", font=font_badge, fill=TEXT_MAIN)
    d.text((WIDTH - 110, 283), "Logarit", font=font_badge, fill=TEXT_MUTED)

    # Drawn bar chart mock
    projects = ["PRJ-Alpha", "C2011-07", "Metro-Line", "Bridge-VN", "Hospital-S2", "Solar-Farm"]
    for i, p in enumerate(projects):
        bx = 100 + i * 155
        h1 = 60 + (i * 27) % 140
        h2 = h1 + 45
        d.rounded_rectangle([bx, HEIGHT - 80 - h1, bx + 28, HEIGHT - 80], 4, fill=(148, 163, 184))
        d.rounded_rectangle([bx + 32, HEIGHT - 80 - h2, bx + 60, HEIGHT - 80], 4, fill=PRIMARY)
        d.text((bx + 5, HEIGHT - 70), p, font=get_font(11, False), fill=TEXT_MUTED)

    img.save('docs/screenshots/dashboard-data.png')

# -------------------------------------------------------------
# 4. PROJECTS - LOADING
# -------------------------------------------------------------
def make_projects_loading():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    draw_topbar(d, "Dự án & Tiến độ", "Quản lý danh mục dự án, hồ sơ khối lượng và kế hoạch thi công")

    # Controls
    d.rounded_rectangle([WIDTH - 420, 84, WIDTH - 240, 118], 8, fill=WHITE, outline=BORDER)
    d.text((WIDTH - 400, 93), "🔍 Tìm theo tên...", font=font_sub, fill=TEXT_MUTED)
    d.rounded_rectangle([WIDTH - 230, 84, WIDTH - 130, 118], 8, fill=WHITE, outline=BORDER)
    d.text((WIDTH - 215, 93), "Trạng thái ▼", font=font_sub, fill=TEXT_MUTED)
    d.rounded_rectangle([WIDTH - 120, 84, WIDTH - 24, 118], 8, fill=PRIMARY)
    d.text((WIDTH - 105, 93), "+ Tạo dự án", font=font_btn, fill=WHITE)

    # 6 Grid Skeletons
    for row in range(2):
        for col in range(3):
            x = 24 + col * 355
            y = 150 + row * 240
            d.rounded_rectangle([x, y, x + 335, y + 215], 12, fill=WHITE, outline=BORDER)
            d.rounded_rectangle([x + 16, y + 16, x + 200, y + 36], 4, fill=SKELETON)
            d.rounded_rectangle([x + 16, y + 46, x + 120, y + 60], 4, fill=SKELETON_LIGHT)
            d.rounded_rectangle([x + 16, y + 90, x + 300, y + 130], 6, fill=SKELETON_LIGHT)
            d.rounded_rectangle([x + 16, y + 160, x + 140, y + 190], 6, fill=SKELETON)

    img.save('docs/screenshots/projects-loading.png')

# -------------------------------------------------------------
# 5. PROJECTS - DATA
# -------------------------------------------------------------
def make_projects_data():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    draw_topbar(d, "Dự án & Tiến độ", "Quản lý danh mục dự án, hồ sơ khối lượng và kế hoạch thi công")

    # Controls
    d.rounded_rectangle([WIDTH - 440, 84, WIDTH - 260, 118], 8, fill=WHITE, outline=BORDER)
    d.text((WIDTH - 425, 93), "🔍 C2011", font=font_sub, fill=TEXT_MAIN)
    d.rounded_rectangle([WIDTH - 250, 84, WIDTH - 130, 118], 8, fill=WHITE, outline=BORDER)
    d.text((WIDTH - 240, 93), "Planning ▼", font=font_sub, fill=TEXT_MAIN)
    d.rounded_rectangle([WIDTH - 120, 84, WIDTH - 24, 118], 8, fill=PRIMARY)
    d.text((WIDTH - 105, 93), "+ Tạo dự án", font=font_btn, fill=WHITE)

    cards = [
        ("C2011-07", "Dự án Nâng cấp Hạ tầng C2011", "Planning", "18 Tasks", "$2,450,000"),
        ("PRJ-Metro01", "Tuyến Metro Số 1 Giai đoạn B", "Execution", "34 Tasks", "$5,800,000"),
        ("IT-Logistics-X", "Trung tâm Phân phối Kho vận ITLG", "Planning", "14 Tasks", "$1,120,000")
    ]
    for i, (code, name, st, tasks, cost) in enumerate(cards):
        x = 24 + i * 355
        y = 150
        d.rounded_rectangle([x, y, x + 335, y + 230], 12, fill=WHITE, outline=BORDER)
        d.text((x + 16, y + 16), code, font=get_font(12, True), fill=PRIMARY)
        d.text((x + 16, y + 38), name, font=get_font(14, True), fill=TEXT_MAIN)
        d.rounded_rectangle([x + 240, y + 14, x + 315, y + 36], 12, fill=PRIMARY_BG)
        d.text((x + 250, y + 18), st, font=font_badge, fill=PRIMARY)
        
        # Details
        d.text((x + 16, y + 90), f"Quy mô: {tasks}", font=font_sub, fill=TEXT_MUTED)
        d.text((x + 16, y + 115), f"Chi phí: {cost}", font=get_font(14, True), fill=SUCCESS)
        
        # Workspace link button
        d.rounded_rectangle([x + 16, y + 165, x + 315, y + 205], 8, fill=PRIMARY)
        d.text((x + 100, y + 176), "Mở Workspace →", font=font_btn, fill=WHITE)

    # Toast Success Overlay
    d.rounded_rectangle([WIDTH - 360, HEIGHT - 85, WIDTH - 24, HEIGHT - 25], 10, fill=WHITE, outline=SUCCESS)
    d.text((WIDTH - 340, HEIGHT - 65), "✓ Đã cập nhật thông tin dự án thành công", font=get_font(12, True), fill=SUCCESS)

    img.save('docs/screenshots/projects-data.png')

# -------------------------------------------------------------
# 6. PROJECTS - EMPTY
# -------------------------------------------------------------
def make_projects_empty():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    draw_topbar(d, "Dự án & Tiến độ", "Quản lý danh mục dự án, hồ sơ khối lượng và kế hoạch thi công")

    # Empty Box
    d.rounded_rectangle([200, 200, WIDTH - 200, 520], 16, fill=WHITE, outline=BORDER)
    d.ellipse([WIDTH//2 - 35, 250, WIDTH//2 + 35, 320], fill=BORDER)
    d.text((WIDTH//2 - 12, 270), "🔍", font=font_title, fill=TEXT_MUTED)
    d.text((WIDTH//2 - 145, 345), "Không tìm thấy dự án nào", font=font_title, fill=TEXT_MAIN)
    d.text((WIDTH//2 - 200, 385), "Thử thay đổi từ khóa tìm kiếm hoặc đặt lại các bộ lọc.", font=font_sub, fill=TEXT_MUTED)
    
    # Action button
    d.rounded_rectangle([WIDTH//2 - 75, 430, WIDTH//2 + 75, 470], 8, fill=PRIMARY)
    d.text((WIDTH//2 - 55, 442), "+ Tạo dự án mới", font=font_btn, fill=WHITE)

    img.save('docs/screenshots/projects-empty.png')

# -------------------------------------------------------------
# 7. WORKSPACE - DATA (Gantt & SSE Stream)
# -------------------------------------------------------------
def make_workspace_data():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    
    # Header
    d.rectangle([0, 0, WIDTH, 64], fill=WHITE, outline=BORDER)
    d.text((24, 16), "← Dự án: C2011-07 (Nâng cấp hạ tầng)", font=font_title, fill=TEXT_MAIN)
    d.rounded_rectangle([420, 20, 500, 44], 12, fill=SUCCESS_BG)
    d.text((435, 25), "Planning", font=font_badge, fill=SUCCESS)
    
    # Real-time SSE Progress bar
    d.rounded_rectangle([520, 16, 760, 48], 8, fill=AMBER_BG, outline=AMBER)
    d.text((535, 23), "⚙ Đang tối ưu GLPO: 65%", font=get_font(11, True), fill=(180, 83, 9))
    d.rounded_rectangle([535, 38, 745, 43], 2, fill=(254, 215, 170))
    d.rounded_rectangle([535, 38, 670, 43], 2, fill=AMBER)

    # Action buttons
    d.rounded_rectangle([WIDTH - 310, 16, WIDTH - 180, 48], 8, fill=PRIMARY_BG)
    d.text((WIDTH - 295, 24), "+ Thêm việc", font=font_btn, fill=PRIMARY)
    d.rounded_rectangle([WIDTH - 170, 16, WIDTH - 24, 48], 8, fill=PRIMARY)
    d.text((WIDTH - 150, 24), "⚡ Chạy GLPO", font=font_btn, fill=WHITE)

    # Workspace Tabs
    tabs = ["Overview", "Network Graph", "Assignment", "AI Pipeline", "Results Panel"]
    for i, t in enumerate(tabs):
        tx = 24 + i * 140
        active = (i == 2)
        d.text((tx, 85), t, font=get_font(13, active), fill=PRIMARY if active else TEXT_MUTED)
        if active:
            d.rectangle([tx - 5, 110, tx + 95, 113], fill=PRIMARY)

    # Gantt Chart Visualizer (CP-SAT Optimal Allocation Schedule)
    d.rounded_rectangle([24, 130, WIDTH - 24, HEIGHT - 30], 12, fill=WHITE, outline=BORDER)
    d.text((44, 145), "Biểu đồ Gantt Phân bổ (Gantt Allocation - CP-SAT Solver)", font=get_font(15, True), fill=TEXT_MAIN)
    d.text((44, 168), "Tiến độ chi tiết từng công việc sau tối ưu GLPO AI (Dựa trên Pydantic Model)", font=font_card_lbl, fill=TEXT_MUTED)
    
    # Legend
    d.rounded_rectangle([WIDTH - 420, 145, WIDTH - 405, 160], 3, fill=AMBER)
    d.text((WIDTH - 400, 146), "⚡ AI Optimized", font=font_badge, fill=TEXT_MAIN)
    d.rounded_rectangle([WIDTH - 290, 145, WIDTH - 275, 160], 3, fill=DANGER)
    d.text((WIDTH - 270, 146), "🔴 Critical Path", font=font_badge, fill=TEXT_MAIN)
    d.rounded_rectangle([WIDTH - 170, 145, WIDTH - 155, 160], 3, fill=(59, 130, 246))
    d.text((WIDTH - 150, 146), "🔵 Normal", font=font_badge, fill=TEXT_MAIN)

    # Time scale header
    d.line([250, 195, WIDTH - 44, 195], fill=BORDER, width=1)
    for hour_idx in range(6):
        hx = 260 + hour_idx * 135
        d.line([hx, 190, hx, 195], fill=TEXT_MUTED, width=1)
        d.text((hx - 10, 178), f"{hour_idx * 120}h", font=font_card_lbl, fill=TEXT_MUTED)

    # CP-SAT Schedule Data (Tasks with real parallel & critical scheduling)
    real_schedule = [
        ("1.1 Khảo sát mặt bằng", 0, 80, DANGER, False, True),
        ("1.2 Ép cọc móng sâu", 80, 200, AMBER, True, True),
        ("1.3 Đặt hàng kết cấu thép", 40, 220, (59, 130, 246), False, False),
        ("2.1 Thi công dầm sàn hầm", 200, 380, DANGER, False, True),
        ("2.2 Lắp dựng kết cấu thép", 240, 420, AMBER, True, False),
        ("3.1 Hoàn thiện & Cơ điện ME", 420, 580, DANGER, True, True),
    ]
    for idx, (tname, s, e, color, is_opt, is_crit) in enumerate(real_schedule):
        y = 210 + idx * 56
        icon = "⚡ " if is_opt else ""
        d.text((44, y + 6), f"{icon}{tname}", font=font_sub, fill=AMBER if is_opt else TEXT_MAIN)
        
        # Grid line background
        d.rounded_rectangle([250, y, WIDTH - 44, y + 30], 4, fill=(248, 250, 252))
        
        # Task bar
        bx1 = 260 + int(s * 1.1)
        bx2 = 260 + int(e * 1.1)
        d.rounded_rectangle([bx1, y + 2, bx2, y + 28], 6, fill=color)
        dur_h = e - s
        d.text((bx1 + 8, y + 7), f"{dur_h}h", font=font_badge, fill=WHITE)

    # Render Tooltip Sample for Task 1.2
    d.rounded_rectangle([420, 270, 780, 360], 8, fill=(30, 41, 59))
    d.text((435, 278), "1.2 Ép cọc móng sâu — ⚡ AI Optimized", font=get_font(12, True), fill=(253, 224, 71))
    d.line([435, 298, 765, 298], fill=(71, 85, 105), width=1)
    d.text((435, 304), "Start: 80.0h | End: 200.0h | Baseline: 160h ➔ 120h", font=font_card_lbl, fill=WHITE)
    d.text((435, 320), "⚙️ Strategy: Crashing | 👥 Extra Workers: +2 | 🔥 OT: +2h/ngày", font=font_card_lbl, fill=(147, 197, 253))
    d.text((435, 336), "💰 Chi phí OT: $18,400 | 💵 Chi phí Thuê thêm: $12,000", font=font_card_lbl, fill=(248, 113, 113))

    img.save('docs/screenshots/workspace-data.png')

# -------------------------------------------------------------
# 8. WORKSPACE - ERROR STATE
# -------------------------------------------------------------
def make_workspace_error():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    
    # Topbar
    d.rectangle([0, 0, WIDTH, 64], fill=WHITE, outline=BORDER)
    d.text((24, 16), "← Không gian làm việc", font=font_title, fill=TEXT_MAIN)

    # Error Box
    d.rounded_rectangle([200, 180, WIDTH - 200, 500], 16, fill=DANGER_BG, outline=DANGER)
    d.ellipse([WIDTH//2 - 35, 230, WIDTH//2 + 35, 300], fill=WHITE, outline=DANGER)
    d.text((WIDTH//2 - 12, 250), "⚠️", font=font_title, fill=DANGER)
    d.text((WIDTH//2 - 130, 325), "Không thể kết nối máy chủ", font=font_title, fill=DANGER)
    d.text((WIDTH//2 - 220, 365), "Không thể tải dữ liệu dự án từ REST Backend. Kiểm tra kết nối mạng hoặc thử lại.", font=font_sub, fill=TEXT_MUTED)
    
    # Retry Button
    d.rounded_rectangle([WIDTH//2 - 70, 410, WIDTH//2 + 70, 450], 8, fill=DANGER)
    d.text((WIDTH//2 - 30, 422), "Thử lại", font=font_btn, fill=WHITE)

    img.save('docs/screenshots/workspace-error.png')

# -------------------------------------------------------------
# 9. WORKSPACE - LOADING
# -------------------------------------------------------------
def make_workspace_loading():
    img = Image.new('RGB', (WIDTH, HEIGHT), BG)
    d = ImageDraw.Draw(img)
    
    d.rectangle([0, 0, WIDTH, 64], fill=WHITE, outline=BORDER)
    d.rounded_rectangle([24, 20, 320, 44], 6, fill=SKELETON)
    d.rounded_rectangle([WIDTH - 160, 16, WIDTH - 24, 48], 8, fill=SKELETON)

    # Tab Skeletons
    for i in range(5):
        d.rounded_rectangle([24 + i * 140, 85, 124 + i * 140, 105], 4, fill=SKELETON_LIGHT)

    # Body Skeletons
    d.rounded_rectangle([24, 130, WIDTH - 24, HEIGHT - 30], 12, fill=WHITE, outline=BORDER)
    d.rounded_rectangle([44, 150, 300, 175], 4, fill=SKELETON)
    for i in range(6):
        d.rounded_rectangle([44, 210 + i * 65, WIDTH - 44, 255 + i * 65], 6, fill=SKELETON_LIGHT)

    img.save('docs/screenshots/workspace-loading.png')

make_dashboard_loading()
make_dashboard_empty()
make_dashboard_data()
make_projects_loading()
make_projects_data()
make_projects_empty()
make_workspace_data()
make_workspace_error()
make_workspace_loading()

print("Generated 9 screenshot mockup PNGs successfully!")

