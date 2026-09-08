from flask import Flask, jsonify, redirect, render_template, request, session, url_for
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///database.db'
app.config['SECRET_KEY'] = 'your_secret_key_here'  # مفتاح الأمان للـ Session
db = SQLAlchemy(app)


# نموذج المستخدمين
class User(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  username = db.Column(db.String(80), unique=True, nullable=False)
  password = db.Column(db.String(200), nullable=False)
  title = db.Column(db.String(120), default='متجري الرقمي')
  bio = db.Column(db.Text, default='أهلاً بك في صفحتي الشخصية')

  links = db.relationship('Link', backref='user', lazy=True)
  leads = db.relationship('Lead', backref='user', lazy=True)


# نموذج الروابط (Link-in-bio)
class Link(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  title = db.Column(db.String(100), nullable=False)
  url = db.Column(db.String(200), nullable=False)
  user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


# نموذج العملاء المحتملين (Leads)
class Lead(db.Model):
  id = db.Column(db.Integer, primary_key=True)
  name = db.Column(db.String(100), nullable=False)
  phone = db.Column(db.String(20), nullable=False)
  service_requested = db.Column(db.String(200), nullable=False)
  status = db.Column(
      db.String(50), default='New'
  )  # الحالات الافتراضية: New, Contacted, Closed
  date = db.Column(db.String(50), nullable=True)
  user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)


# إنشاء الجداول تلقائياً لو مش موجودة
with app.app_context():
  db.create_all()


# --- مسارات المصادقة الموحدة (Single Page Auth) ---

# توجيه الصفحة الرئيسية مباشرة لصفحة الدخول/التسجيل الموحدة
@app.route('/')
def home():
  return redirect(url_for('auth_page'))


# عرض صفحة الدخول والتسجيل الموحدة
@app.route('/auth')
def auth_page():
  return render_template('auth.html')


# API تسجيل حساب جديد
@app.route('/api/register', methods=['POST'])
def api_register():
  data = request.get_json()
  username = data.get('username')
  password = data.get('password')

  if not username or not password:
    return jsonify({'success': False, 'message': 'يرجى إدخال البيانات كاملة'}), 400

  if User.query.filter_by(username=username).first():
    return (
        jsonify(
            {'success': False, 'message': 'اسم المستخدم مستخدم مسبقاً!'}
        ),
        400,
    )

  hashed_password = generate_password_hash(password)
  new_user = User(username=username, password=hashed_password)
  db.session.add(new_user)
  db.session.commit()
  return jsonify(
      {'success': True, 'message': 'تم إنشاء الحساب بنجاح، يمكنك الدخول الآن'}
  )


# API تسجيل الدخول
@app.route('/api/login', methods=['POST'])
def api_login():
  data = request.get_json()
  username = data.get('username')
  password = data.get('password')

  user = User.query.filter_by(username=username).first()
  if user and check_password_hash(user.password, password):
    session['user_id'] = user.id  # حفظ جلسة المستخدم
    return jsonify({'success': True, 'user_id': user.id})

  return jsonify(
      {'success': False, 'message': 'خطأ في اسم المستخدم أو كلمة المرور'}
  ), 401


# تسجيل الخروج
@app.route('/logout')
def logout():
  session.pop('user_id', None)
  return redirect(url_for('auth_page'))


# --- المسارات الرئيسية للـ CRM والبايو والتحكم ---

# صفحة البايو العامة الخاصة بالمستخدم
@app.route('/store/<int:user_id>')
def store_page(user_id):
  user = User.query.get_or_404(user_id)
  return render_template('store.html', user=user)


# لوحة التحكم الخاصة بالمستخدم (CRM Dashboard)
@app.route('/crm/<int:user_id>')
def crm_dashboard(user_id):
  user = User.query.get_or_404(user_id)
  return render_template('crm.html', user_id=user_id)


# API لإستقبال بيانات الـ Lead الجديد من صفحة البايو
@app.route('/api/submit-lead/<int:user_id>', methods=['POST'])
def submit_lead(user_id):
  try:
    data = request.get_json()
    new_lead = Lead(
        name=data.get('name'),
        phone=data.get('phone'),
        service_requested=data.get('service_requested'),
        status='New',
        date=data.get('date'),
        user_id=user_id,
    )
    db.session.add(new_lead)
    db.session.commit()
    return jsonify({'success': True, 'message': 'Lead added successfully'}), 201
  except Exception as e:
    return jsonify({'success': False, 'error': str(e)}), 400


# API لجلب كافة بيانات الداشبورد والـ Leads الخاصة بالمستخدم
@app.route('/api/crm/data/<int:user_id>')
def crm_data(user_id):
  user = User.query.get_or_404(user_id)
  leads_list = []
  for lead in user.leads:
    leads_list.append({
        'id': lead.id,
        'name': lead.name,
        'phone': lead.phone,
        'service_requested': lead.service_requested,
        'status': lead.status,
        'date': lead.date,
    })

  return jsonify({
      'profile': {'title': user.title, 'bio': user.bio},
      'leads': leads_list,
  })


# API لتحديث بيانات البروفايل (عنوان المتجر والبايو)
@app.route('/api/crm/update-profile/<int:user_id>', methods=['POST'])
def update_profile(user_id):
  data = request.get_json()
  user = User.query.get_or_404(user_id)
  user.title = data.get('title', user.title)
  user.bio = data.get('bio', user.bio)
  db.session.commit()
  return jsonify({'success': True, 'message': 'Profile updated successfully'})


# API لتحديث حالة العميل (Lead Status) بضغطة زر
@app.route('/api/crm/update-lead-status/<int:lead_id>', methods=['POST'])
def update_lead_status(lead_id):
  data = request.get_json()
  new_status = data.get('status')

  lead = Lead.query.get_or_404(lead_id)
  lead.status = new_status
  db.session.commit()

  return (
      jsonify(
          {'success': True, 'message': 'Lead status updated successfully'}
      ),
      200,
  )


if __name__ == '__main__':
  app.run(debug=True)