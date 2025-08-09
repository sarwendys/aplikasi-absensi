# app.py (Versi Final dengan Rekap Nilai Baru)

import sqlite3
import datetime
from flask import Flask, render_template, request, redirect, url_for, jsonify, make_response
from weasyprint import HTML
from calendar import monthrange
from collections import defaultdict

app = Flask(__name__)

# Fungsi init_db() dan fungsi-fungsi lain yang tidak berubah bisa disalin dari file sebelumnya.
# Kode di bawah ini adalah file lengkap yang sudah diperbarui.

def init_db():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('CREATE TABLE IF NOT EXISTS kelas (id INTEGER PRIMARY KEY, nama_kelas TEXT NOT NULL UNIQUE)')
    cursor.execute('CREATE TABLE IF NOT EXISTS siswa (id INTEGER PRIMARY KEY, nama_siswa TEXT NOT NULL, kelas_id INTEGER, FOREIGN KEY (kelas_id) REFERENCES kelas (id))')
    cursor.execute('CREATE TABLE IF NOT EXISTS guru (id INTEGER PRIMARY KEY, nama_guru TEXT NOT NULL UNIQUE)')
    cursor.execute('CREATE TABLE IF NOT EXISTS absensi (id INTEGER PRIMARY KEY, siswa_id INTEGER, guru_id INTEGER, tanggal TEXT, jam TEXT, status TEXT, FOREIGN KEY (siswa_id) REFERENCES siswa (id), FOREIGN KEY (guru_id) REFERENCES guru (id))')
    cursor.execute('CREATE TABLE IF NOT EXISTS nilai (id INTEGER PRIMARY KEY, siswa_id INTEGER, guru_id INTEGER, tanggal_kegiatan TEXT, deskripsi TEXT, nilai TEXT, FOREIGN KEY (siswa_id) REFERENCES siswa (id), FOREIGN KEY (guru_id) REFERENCES guru (id))')
    conn.commit()
    conn.close()

# Rute yang tidak berubah (index, get_siswa, kelola_kelas, dll.)
@app.route('/', methods=['GET', 'POST'])
def index():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    if request.method == 'POST':
        tanggal = request.form.get('tanggal_absen')
        jam = datetime.datetime.now().strftime('%H:%M:%S')
        guru_id = request.form.get('guru_id')
        for siswa_id, status in request.form.items():
            if siswa_id.startswith('status_'):
                id_siswa = siswa_id.split('_')[1]
                cursor.execute('INSERT INTO absensi (siswa_id, guru_id, tanggal, jam, status) VALUES (?, ?, ?, ?, ?)', 
                               (id_siswa, guru_id, tanggal, jam, status))
        conn.commit()
        conn.close()
        return redirect(url_for('riwayat_absensi'))
    cursor.execute('SELECT * FROM kelas ORDER BY nama_kelas')
    daftar_kelas = cursor.fetchall()
    cursor.execute('SELECT * FROM guru ORDER BY nama_guru')
    daftar_guru = cursor.fetchall()
    conn.close()
    tanggal_default = datetime.date.today().strftime('%Y-%m-%d')
    return render_template('index.html', daftar_kelas=daftar_kelas, daftar_guru=daftar_guru, tanggal_default=tanggal_default)

@app.route('/riwayat_absensi', methods=['GET', 'POST'])
def riwayat_absensi():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM kelas ORDER BY nama_kelas')
    daftar_kelas = cursor.fetchall()
    cursor.execute('SELECT * FROM guru ORDER BY nama_guru')
    daftar_guru = cursor.fetchall()
    rekap_absensi = []
    kelas_terpilih = None
    guru_terpilih = None
    semester_terpilih = None
    tahun_ajaran = None
    if request.method == 'POST' and 'filter_data' in request.form:
        kelas_id = request.form.get('kelas_id')
        guru_id = request.form.get('guru_id')
        semester = request.form.get('semester')
        tahun = int(request.form.get('tahun_ajaran'))
        if semester == 'ganjil':
            start_date = f"{tahun}-07-01"
            end_date = f"{tahun}-12-31"
        else:
            start_date = f"{tahun + 1}-01-01"
            end_date = f"{tahun + 1}-06-30"
        if kelas_id and guru_id and semester and tahun:
            kelas_terpilih = kelas_id
            guru_terpilih = guru_id
            semester_terpilih = semester
            tahun_ajaran = tahun
            cursor.execute('''
                SELECT s.nama_siswa,
                    SUM(CASE WHEN a.status = 'Hadir' THEN 1 ELSE 0 END), SUM(CASE WHEN a.status = 'Sakit' THEN 1 ELSE 0 END),
                    SUM(CASE WHEN a.status = 'Izin' THEN 1 ELSE 0 END), SUM(CASE WHEN a.status = 'Alpa' THEN 1 ELSE 0 END)
                FROM siswa s
                LEFT JOIN absensi a ON s.id = a.siswa_id AND a.guru_id = ? AND a.tanggal BETWEEN ? AND ?
                WHERE s.kelas_id = ? GROUP BY s.id, s.nama_siswa ORDER BY s.nama_siswa
            ''', (guru_id, start_date, end_date, kelas_id))
            rekap_absensi = cursor.fetchall()
    tanggal_hari_ini = datetime.date.today().strftime('%Y-%m-%d')
    tahun_sekarang = datetime.date.today().year
    conn.close()
    return render_template('riwayat_absensi.html', daftar_kelas=daftar_kelas, daftar_guru=daftar_guru, rekap_absensi=rekap_absensi, kelas_terpilih=kelas_terpilih, guru_terpilih=guru_terpilih, semester_terpilih=semester_terpilih, tahun_ajaran=tahun_ajaran, tahun_sekarang=tahun_sekarang, tanggal_hari_ini=tanggal_hari_ini)

# --- RUTE REKAP NILAI (DIPERBARUI TOTAL) ---
@app.route('/rekap_nilai', methods=['GET', 'POST'])
def rekap_nilai():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM kelas ORDER BY nama_kelas')
    daftar_kelas = cursor.fetchall()
    cursor.execute('SELECT * FROM guru ORDER BY nama_guru')
    daftar_guru = cursor.fetchall()
    
    rekap_nilai = []
    kelas_terpilih = None
    guru_terpilih = None
    nama_kelas = ""
    semester_terpilih = None
    tahun_ajaran = None

    if request.method == 'POST' and 'filter_data' in request.form:
        kelas_id = request.form.get('kelas_id')
        guru_id = request.form.get('guru_id')
        semester = request.form.get('semester')
        tahun = int(request.form.get('tahun_ajaran'))

        if semester == 'ganjil':
            start_date = f"{tahun}-07-01"
            end_date = f"{tahun}-12-31"
        else:
            start_date = f"{tahun + 1}-01-01"
            end_date = f"{tahun + 1}-06-30"
        
        if kelas_id and guru_id and semester and tahun:
            kelas_terpilih = kelas_id
            guru_terpilih = guru_id
            semester_terpilih = semester
            tahun_ajaran = tahun

            cursor.execute('SELECT nama_kelas FROM kelas WHERE id = ?', (kelas_id,))
            nama_kelas = cursor.fetchone()[0]

            cursor.execute('''
                SELECT s.nama_siswa, n.nilai
                FROM nilai n JOIN siswa s ON n.siswa_id = s.id
                WHERE s.kelas_id = ? AND n.guru_id = ? AND n.tanggal_kegiatan BETWEEN ? AND ?
                ORDER BY s.nama_siswa
            ''', (kelas_id, guru_id, start_date, end_date))
            
            raw_grades = cursor.fetchall()
            
            # Proses data untuk rekap di web
            student_grades_summary = defaultdict(list)
            for nama, nilai in raw_grades:
                try:
                    student_grades_summary[nama].append(float(nilai))
                except (ValueError, TypeError):
                    continue # Abaikan nilai yang tidak bisa diubah ke angka

            processed_rekap = []
            for name, grades in sorted(student_grades_summary.items()):
                if grades:
                    average = sum(grades) / len(grades)
                    processed_rekap.append({'name': name, 'grades': sorted(grades), 'average': average})
            rekap_nilai = processed_rekap

    tahun_sekarang = datetime.date.today().year
    conn.close()
    return render_template('rekap_nilai.html', daftar_kelas=daftar_kelas, daftar_guru=daftar_guru, rekap_nilai=rekap_nilai,
                           kelas_terpilih=kelas_terpilih, guru_terpilih=guru_terpilih, nama_kelas=nama_kelas,
                           semester_terpilih=semester_terpilih, tahun_ajaran=tahun_ajaran, tahun_sekarang=tahun_sekarang)

# --- RUTE UNDUH PDF BARU UNTUK NILAI ---

@app.route('/unduh_nilai_bulanan_pdf', methods=['POST'])
def unduh_nilai_bulanan_pdf():
    kelas_id = request.form.get('kelas_id')
    guru_id = request.form.get('guru_id')
    semester = request.form.get('semester')
    tahun = int(request.form.get('tahun_ajaran'))

    if semester == 'ganjil':
        start_date = f"{tahun}-07-01"
        end_date = f"{tahun}-12-31"
    else:
        start_date = f"{tahun + 1}-01-01"
        end_date = f"{tahun + 1}-06-30"

    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT nama_kelas FROM kelas WHERE id = ?', (kelas_id,))
    nama_kelas = cursor.fetchone()[0]
    cursor.execute('''
        SELECT s.nama_siswa, n.tanggal_kegiatan, n.deskripsi, n.nilai
        FROM nilai n JOIN siswa s ON n.siswa_id = s.id
        WHERE s.kelas_id = ? AND n.guru_id = ? AND n.tanggal_kegiatan BETWEEN ? AND ?
        ORDER BY n.tanggal_kegiatan, s.nama_siswa
    ''', (kelas_id, guru_id, start_date, end_date))
    
    raw_grades = cursor.fetchall()
    conn.close()

    monthly_grades = defaultdict(list)
    for nama_siswa, tanggal, deskripsi, nilai in raw_grades:
        month_year = datetime.datetime.strptime(tanggal, '%Y-%m-%d').strftime('%B %Y')
        monthly_grades[month_year].append({'nama_siswa': nama_siswa, 'deskripsi': deskripsi, 'nilai': nilai})

    html_out = render_template('nilai_bulanan_pdf.html', monthly_grades=dict(sorted(monthly_grades.items())), nama_kelas=nama_kelas)
    pdf = HTML(string=html_out).write_pdf()
    
    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=Daftar_Nilai_Bulanan_{nama_kelas}.pdf'
    return response

@app.route('/unduh_nilai_semester_pdf', methods=['POST'])
def unduh_nilai_semester_pdf():
    kelas_id = request.form.get('kelas_id')
    guru_id = request.form.get('guru_id')
    semester = request.form.get('semester')
    tahun = int(request.form.get('tahun_ajaran'))
    
    if semester == 'ganjil':
        start_date = f"{tahun}-07-01"
        end_date = f"{tahun}-12-31"
        judul_periode = f"Semester Ganjil T.A. {tahun}/{tahun+1}"
    else:
        start_date = f"{tahun + 1}-01-01"
        end_date = f"{tahun + 1}-06-30"
        judul_periode = f"Semester Genap T.A. {tahun}/{tahun+1}"
        
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT nama_kelas FROM kelas WHERE id = ?', (kelas_id,))
    nama_kelas = cursor.fetchone()[0]
    cursor.execute('SELECT nama_guru FROM guru WHERE id = ?', (guru_id,))
    nama_guru = cursor.fetchone()[0]
    cursor.execute('''
        SELECT s.nama_siswa, n.nilai
        FROM nilai n JOIN siswa s ON n.siswa_id = s.id
        WHERE s.kelas_id = ? AND n.guru_id = ? AND n.tanggal_kegiatan BETWEEN ? AND ?
        ORDER BY s.nama_siswa
    ''', (kelas_id, guru_id, start_date, end_date))
    raw_grades = cursor.fetchall()
    conn.close()

    students_grades = defaultdict(list)
    for nama, nilai in raw_grades:
        students_grades[nama].append(nilai)
    
    processed_list = [{'name': name, 'grades': grades} for name, grades in sorted(students_grades.items())]

    judul_laporan = f"REKAPITULASI NILAI AKHIR"
    tanggal_cetak = datetime.datetime.now().strftime('%d %B %Y')

    html_out = render_template('nilai_semester_pdf.html', students_grades=processed_list, judul_laporan=judul_laporan,
                               judul_periode=judul_periode, nama_kelas=nama_kelas, nama_guru=nama_guru, tanggal_cetak=tanggal_cetak)
    pdf = HTML(string=html_out).write_pdf()
    
    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=Rekap_Nilai_Semester_{nama_kelas}.pdf'
    return response

# --- Sisa Kode (tidak berubah) ---
@app.route('/unduh_absensi_pdf', methods=['POST'])
def unduh_absensi_pdf():
    # ... (kode fungsi ini tidak berubah, salin dari versi sebelumnya)
    kelas_id = request.form.get('kelas_id')
    guru_id = request.form.get('guru_id')
    periode = request.form.get('periode')
    tanggal_ref_str = request.form.get('tanggal_ref')
    tanggal_ref = datetime.datetime.strptime(tanggal_ref_str, '%Y-%m-%d').date()
    if periode == 'mingguan':
        start_date = tanggal_ref - datetime.timedelta(days=tanggal_ref.weekday())
        end_date = start_date + datetime.timedelta(days=6)
        judul_periode = f"Periode: {start_date.strftime('%d %B %Y')} - {end_date.strftime('%d %B %Y')}"
    elif periode == 'bulanan':
        start_date = tanggal_ref.replace(day=1)
        _, last_day = monthrange(tanggal_ref.year, tanggal_ref.month)
        end_date = tanggal_ref.replace(day=last_day)
        judul_periode = f"Periode: {start_date.strftime('%d %B')} - {end_date.strftime('%d %B %Y')}"
    elif periode == 'semester':
        if tanggal_ref.month >= 7:
            start_date = tanggal_ref.replace(month=7, day=1)
            end_date = tanggal_ref.replace(month=12, day=31)
            judul_periode = f"Periode: {start_date.strftime('%d Juli %Y')} - {end_date.strftime('%d Desember %Y')}"
        else:
            start_date = tanggal_ref.replace(month=1, day=1)
            end_date = tanggal_ref.replace(month=6, day=30)
            judul_periode = f"Periode: {start_date.strftime('%d Januari %Y')} - {end_date.strftime('%d Juni %Y')}"
    else:
        return "Periode tidak valid.", 400
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT nama_kelas FROM kelas WHERE id = ?', (kelas_id,))
    nama_kelas = cursor.fetchone()[0]
    cursor.execute('SELECT nama_guru FROM guru WHERE id = ?', (guru_id,))
    nama_guru = cursor.fetchone()[0]
    cursor.execute('''
        SELECT s.id, s.nama_siswa, a.tanggal, a.status
        FROM siswa s
        LEFT JOIN absensi a ON s.id = a.siswa_id AND a.guru_id = ? AND a.tanggal BETWEEN ? AND ?
        WHERE s.kelas_id = ? ORDER BY s.nama_siswa, a.tanggal
    ''', (guru_id, start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d'), kelas_id))
    raw_data = cursor.fetchall()
    conn.close()
    students_data = {}
    unique_dates = set()
    for siswa_id, nama_siswa, tanggal, status in raw_data:
        if siswa_id not in students_data:
            students_data[siswa_id] = {'name': nama_siswa, 'attendance': {}, 'summary': {'H': 0, 'S': 0, 'I': 0, 'A': 0}}
        if tanggal and status:
            unique_dates.add(tanggal)
            dt_object = datetime.datetime.strptime(tanggal, '%Y-%m-%d')
            formatted_date = f"{dt_object.day}/{dt_object.month}"
            status_char = status[0].upper()
            students_data[siswa_id]['attendance'][formatted_date] = status_char
            if status_char in students_data[siswa_id]['summary']:
                students_data[siswa_id]['summary'][status_char] += 1
    sorted_dates = sorted(list(unique_dates))
    formatted_sorted_dates = []
    for d in sorted_dates:
        dt_object = datetime.datetime.strptime(d, '%Y-%m-%d')
        formatted_sorted_dates.append(f"{dt_object.day}/{dt_object.month}")
    final_student_list = list(students_data.values())
    if periode == 'mingguan':
        judul_laporan = f"REKAPITULASI ABSENSI MINGGUAN KELAS {nama_kelas.upper()}"
    elif periode == 'bulanan':
        judul_laporan = f"REKAPITULASI ABSENSI BULAN {start_date.strftime('%B').upper()} KELAS {nama_kelas.upper()}"
    elif periode == 'semester':
        judul_laporan = f"REKAPITULASI ABSENSI SEMESTER {'GANJIL' if start_date.month >= 7 else 'GENAP'} T.A. {start_date.year}/{start_date.year + 1}"
    tanggal_cetak = datetime.datetime.now().strftime('%d %B %Y')
    html_out = render_template('absensi_pdf.html', students_data=final_student_list, dates=formatted_sorted_dates, judul_laporan=judul_laporan, judul_periode=judul_periode, nama_guru=nama_guru, tanggal_cetak=tanggal_cetak)
    pdf = HTML(string=html_out).write_pdf()
    response = make_response(pdf)
    response.headers['Content-Type'] = 'application/pdf'
    response.headers['Content-Disposition'] = f'attachment; filename=Rekap_Matriks_Absensi_{nama_kelas}_{periode}.pdf'
    return response

@app.route('/get_siswa/<int:kelas_id>')
def get_siswa(kelas_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM siswa WHERE kelas_id = ? ORDER BY nama_siswa', (kelas_id,))
    daftar_siswa = cursor.fetchall()
    conn.close()
    return jsonify([{'id': row[0], 'nama': row[1]} for row in daftar_siswa])

@app.route('/kelola_kelas', methods=['GET', 'POST'])
def kelola_semua_kelas():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    if request.method == 'POST':
        nama_kelas = request.form['nama_kelas'].strip()
        if nama_kelas:
            cursor.execute('INSERT OR IGNORE INTO kelas (nama_kelas) VALUES (?)', (nama_kelas,))
            conn.commit()
        return redirect(url_for('kelola_semua_kelas'))
    cursor.execute('SELECT * FROM kelas ORDER BY nama_kelas')
    daftar_kelas = cursor.fetchall()
    conn.close()
    return render_template('kelola_semua_kelas.html', daftar_kelas=daftar_kelas)

@app.route('/kelas/<int:kelas_id>/manage', methods=['GET', 'POST'])
def manage_satu_kelas(kelas_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    if request.method == 'POST':
        daftar_nama_siswa = request.form['daftar_nama_siswa']
        list_nama = daftar_nama_siswa.split('\n')
        for nama in list_nama:
            nama_bersih = nama.strip()
            if nama_bersih:
                cursor.execute('INSERT INTO siswa (nama_siswa, kelas_id) VALUES (?, ?)', (nama_bersih, kelas_id))
        conn.commit()
        return redirect(url_for('manage_satu_kelas', kelas_id=kelas_id))
    cursor.execute('SELECT nama_kelas FROM kelas WHERE id = ?', (kelas_id,))
    nama_kelas = cursor.fetchone()[0]
    cursor.execute('SELECT * FROM siswa WHERE kelas_id = ? ORDER BY nama_siswa', (kelas_id,))
    daftar_siswa = cursor.fetchall()
    conn.close()
    return render_template('manage_satu_kelas.html', daftar_siswa=daftar_siswa, kelas_id=kelas_id, nama_kelas=nama_kelas)

@app.route('/kelas/<int:kelas_id>/input_nilai', methods=['GET', 'POST'])
def input_nilai(kelas_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    if request.method == 'POST':
        tanggal = request.form['tanggal_kegiatan']
        deskripsi = request.form['deskripsi']
        guru_id = request.form.get('guru_id') 
        for key, nilai in request.form.items():
            if key.startswith('nilai_'):
                siswa_id = key.split('_')[1]
                if nilai.strip():
                    cursor.execute('INSERT INTO nilai (siswa_id, guru_id, tanggal_kegiatan, deskripsi, nilai) VALUES (?, ?, ?, ?, ?)',
                                   (siswa_id, guru_id, tanggal, deskripsi, nilai.strip()))
        conn.commit()
        conn.close()
        return redirect(url_for('rekap_nilai'))
    cursor.execute('SELECT nama_kelas FROM kelas WHERE id = ?', (kelas_id,))
    nama_kelas = cursor.fetchone()[0]
    cursor.execute('SELECT * FROM siswa WHERE kelas_id = ? ORDER BY nama_siswa', (kelas_id,))
    daftar_siswa = cursor.fetchall()
    cursor.execute('SELECT * FROM guru ORDER BY nama_guru')
    daftar_guru = cursor.fetchall()
    conn.close()
    tanggal_default = datetime.date.today().strftime('%Y-%m-%d')
    return render_template('input_nilai.html', daftar_siswa=daftar_siswa, kelas_id=kelas_id, nama_kelas=nama_kelas, daftar_guru=daftar_guru, tanggal_default=tanggal_default)

@app.route('/kelas/delete/<int:kelas_id>', methods=['POST'])
def delete_kelas(kelas_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('DELETE FROM absensi WHERE siswa_id IN (SELECT id FROM siswa WHERE kelas_id = ?)', (kelas_id,))
    cursor.execute('DELETE FROM nilai WHERE siswa_id IN (SELECT id FROM siswa WHERE kelas_id = ?)', (kelas_id,))
    cursor.execute('DELETE FROM siswa WHERE kelas_id = ?', (kelas_id,))
    cursor.execute('DELETE FROM kelas WHERE id = ?', (kelas_id,))
    conn.commit()
    conn.close()
    return redirect(url_for('kelola_semua_kelas'))

@app.route('/siswa/delete/<int:siswa_id>', methods=['POST'])
def delete_siswa(siswa_id):
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    cursor.execute('SELECT kelas_id FROM siswa WHERE id = ?', (siswa_id,))
    result = cursor.fetchone()
    if result:
        kelas_id = result[0]
        cursor.execute('DELETE FROM absensi WHERE siswa_id = ?', (siswa_id,))
        cursor.execute('DELETE FROM nilai WHERE siswa_id = ?', (siswa_id,))
        cursor.execute('DELETE FROM siswa WHERE id = ?', (siswa_id,))
        conn.commit()
        conn.close()
        return redirect(url_for('manage_satu_kelas', kelas_id=kelas_id))
    conn.close()
    return redirect(url_for('kelola_semua_kelas'))

@app.route('/kelola_guru', methods=['GET', 'POST'])
def kelola_guru():
    conn = sqlite3.connect('database.db')
    cursor = conn.cursor()
    if request.method == 'POST':
        if 'nama_guru' in request.form:
            nama_guru = request.form['nama_guru'].strip()
            if nama_guru:
                cursor.execute('INSERT OR IGNORE INTO guru (nama_guru) VALUES (?)', (nama_guru,))
        elif 'delete_id' in request.form:
            cursor.execute('DELETE FROM guru WHERE id = ?', (request.form['delete_id'],))
        conn.commit()
        return redirect(url_for('kelola_guru'))
    cursor.execute('SELECT * FROM guru ORDER BY nama_guru')
    daftar_guru = cursor.fetchall()
    conn.close()
    return render_template('kelola_guru.html', daftar_guru=daftar_guru)

if __name__ == '__main__':
    init_db()
    app.run(debug=True, port=5001)