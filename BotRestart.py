import os
import requests
import json
from telegram import Update
from telegram.ext import Application, CommandHandler, CallbackContext

# --- Lấy thông tin cấu hình từ biến môi trường ---
# (Giữ nguyên phần default của bạn để test, nhưng khi deploy Docker nên xóa đi)
TELEGRAM_TOKEN = os.environ.get('TELEGRAM_TOKEN')
JENKINS_URL = os.environ.get('JENKINS_URL', 'http://10.168.3.144:8089')
JENKINS_USER = os.environ.get('JENKINS_USER', 'his')
JENKINS_TOKEN = os.environ.get('JENKINS_TOKEN')
JENKINS_JOB_NAME = os.environ.get('JENKINS_JOB', 'RESTART_HISTEST')

# SUPER_ADMIN_ID là ID của BẠN
try:
    SUPER_ADMIN_ID = int(os.environ.get('SUPER_ADMIN_ID', '6474818030'))
except (TypeError, ValueError):
    print("LỖI NGHIÊM TRỌNG: SUPER_ADMIN_ID chưa được đặt hoặc không phải là số.")
    exit(1)

# Tên file để lưu danh sách user
# Sửa thành /data/authorized_users.json để dễ map volume trong Docker
USERS_FILE = '/data/authorized_users.json' 

# --- Các hàm trợ giúp cho việc đọc/ghi file ---

def load_authorized_users() -> list:
    """Tải danh sách ID từ file JSON."""
    if not os.path.exists(USERS_FILE):
        return []
    try:
        with open(USERS_FILE, 'r') as f:
            return json.load(f)
    except json.JSONDecodeError:
        return []

def save_authorized_users(user_list: list):
    """Lưu danh sách ID vào file JSON."""
    # Đảm bảo thư mục /data tồn tại
    os.makedirs(os.path.dirname(USERS_FILE), exist_ok=True)
    with open(USERS_FILE, 'w') as f:
        json.dump(user_list, f, indent=2)

def is_authorized(user_id: int, context: CallbackContext) -> bool:
    """Kiểm tra xem user có quyền (là Super Admin hoặc trong danh sách)."""
    if user_id == SUPER_ADMIN_ID:
        return True
    
    authorized_users = context.bot_data.get('authorized_users', [])
    return user_id in authorized_users

# --- Các hàm xử lý lệnh (ĐÃ SỬA THÀNH ASYNC) ---

async def restart_command(update: Update, context: CallbackContext):
    user_id = update.effective_user.id
    chat_id = update.effective_chat.id

    # 1. Kiểm tra quyền hạn
    if not is_authorized(user_id, context):
        await update.message.reply_text("⛔ Bạn không có quyền thực hiện lệnh này.")
        return

    await update.message.reply_text(f"🚀 Đã nhận lệnh restart. Gửi yêu cầu đến Jenkins...")

    trigger_url = f"{JENKINS_URL}/job/{JENKINS_JOB_NAME}/buildWithParameters"
    
    try:
        # Lưu ý: requests.post là đồng bộ. 
        # Nó sẽ block thread này, nhưng không block cả bot.
        # Để tối ưu, có thể dùng thư viện 'httpx' (async)
        response = requests.post(
            trigger_url,
            auth=(JENKINS_USER, JENKINS_TOKEN),
            params={'TELEGRAM_CHAT_ID': chat_id,
                    'BOT_TOKEN': TELEGRAM_TOKEN}
        )
        if response.status_code in (200, 201, 202):
            await update.message.reply_text("✅ Jenkins đã nhận lệnh. Đang thực thi...")
        else:
            await update.message.reply_text(f"❌ Lỗi khi gọi Jenkins: {response.status_code}\n{response.text}")
    
    except Exception as e:
        await update.message.reply_text(f"❌ Lỗi nghiêm trọng khi kết nối Jenkins:\n{str(e)}")

# --- Lệnh quản lý user (ĐÃ SỬA THÀNH ASYNC) ---

async def add_user_command(update: Update, context: CallbackContext):
    """(Super Admin) Thêm một user vào danh sách."""
    if update.effective_user.id != SUPER_ADMIN_ID:
        await update.message.reply_text("⛔ Lệnh này chỉ dành cho Super Admin.")
        return

    try:
        # Lấy ID từ lệnh, ví dụ: /adduser 123456
        user_id_to_add = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("Sử dụng: /adduser <user_id>")
        return

    authorized_users = context.bot_data.get('authorized_users', [])
    
    if user_id_to_add in authorized_users:
        await update.message.reply_text(f"User {user_id_to_add} đã có quyền.")
    else:
        authorized_users.append(user_id_to_add)
        context.bot_data['authorized_users'] = authorized_users
        save_authorized_users(authorized_users) # Ghi file (đồng bộ)
        await update.message.reply_text(f"✅ Đã thêm User {user_id_to_add} vào danh sách được phép.")

async def del_user_command(update: Update, context: CallbackContext):
    """(Super Admin) Xóa một user khỏi danh sách."""
    if update.effective_user.id != SUPER_ADMIN_ID:
        await update.message.reply_text("⛔ Lệnh này chỉ dành cho Super Admin.")
        return
        
    try:
        user_id_to_del = int(context.args[0])
    except (IndexError, ValueError):
        await update.message.reply_text("Sử dụng: /deluser <user_id>")
        return

    authorized_users = context.bot_data.get('authorized_users', [])
    
    if user_id_to_del in authorized_users:
        authorized_users.remove(user_id_to_del)
        context.bot_data['authorized_users'] = authorized_users
        save_authorized_users(authorized_users) # Ghi file (đồng bộ)
        await update.message.reply_text(f"✅ Đã xóa User {user_id_to_del} khỏi danh sách.")
    else:
        await update.message.reply_text(f"User {user_id_to_del} không tìm thấy trong danh sách.")

async def list_users_command(update: Update, context: CallbackContext):
    """(Super Admin) Liệt kê các user có quyền."""
    if update.effective_user.id != SUPER_ADMIN_ID:
        await update.message.reply_text("⛔ Lệnh này chỉ dành cho Super Admin.")
        return

    authorized_users = context.bot_data.get('authorized_users', [])
    
    message = f"👑 *Super Admin:* `{SUPER_ADMIN_ID}`\n\n"

    if not authorized_users:
        message += "Danh sách user được cấp quyền khác đang trống."
    else:
        message += "Danh sách User được cấp quyền khác:\n"
        for user_id in authorized_users:
            message += f"- `{user_id}`\n"
        
    await update.message.reply_text(message, parse_mode='Markdown')

# --- HÀM ĐỂ LẤY USER ID (ĐÃ SỬA THÀNH ASYNC) ---
async def my_id_command(update: Update, context: CallbackContext):
    """Gửi lại cho người dùng User ID của chính họ."""
    user_id = update.effective_user.id
    # Gửi ID trong định dạng code (Markdown) để dễ copy
    await update.message.reply_text(f"🆔 User ID của bạn là:\n`{user_id}`", parse_mode='Markdown')

def main():
    # Sử dụng Application.builder()
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    
    # Tải danh sách user vào bộ nhớ
    application.bot_data['authorized_users'] = load_authorized_users()
    print(f"Đã tải {len(application.bot_data['authorized_users'])} user vào bộ nhớ.")
    
    # Đăng ký lệnh
    application.add_handler(CommandHandler("restart", restart_command))
    application.add_handler(CommandHandler("adduser", add_user_command))
    application.add_handler(CommandHandler("deluser", del_user_command))
    application.add_handler(CommandHandler("listusers", list_users_command))
    application.add_handler(CommandHandler("myid", my_id_command))
    
    print("Bot đang chạy...")
    
    # Chạy bot
    application.run_polling()

if __name__ == '__main__':
    main()