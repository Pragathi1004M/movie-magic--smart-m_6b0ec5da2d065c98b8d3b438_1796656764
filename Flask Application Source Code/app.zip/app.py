from flask import Flask, render_template, request, redirect, url_for, session, flash
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = "moviemagic_secret_key"

def get_db():
    conn = sqlite3.connect("moviemagic.db")
    conn.row_factory = sqlite3.Row
    return conn


def create_database():
    conn = get_db()

    conn.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL
        )
    """)

    conn.execute("""
        CREATE TABLE IF NOT EXISTS bookings (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            movie TEXT NOT NULL,
            showtime TEXT NOT NULL,
            seat TEXT NOT NULL,
            price INTEGER NOT NULL,
            UNIQUE(movie, showtime, seat)
        )
    """)

    # Add user_email to an existing bookings table if needed
    columns = [
        row["name"]
        for row in conn.execute("PRAGMA table_info(bookings)").fetchall()
    ]

    if "user_email" not in columns:
        conn.execute("ALTER TABLE bookings ADD COLUMN user_email TEXT")

    conn.commit()
    conn.close()


@app.route('/')
def home():
    return render_template('index.html')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        name = request.form.get('name', '').strip()
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        if not name or not email or not password:
            return render_template(
                'register.html',
                error="Please fill in all fields."
            )

        if len(password) < 6:
            return render_template(
                'register.html',
                error="Password must contain at least 6 characters."
            )

        conn = get_db()

        try:
            hashed_password = generate_password_hash(password)

            conn.execute("""
                INSERT INTO users (name, email, password)
                VALUES (?, ?, ?)
            """, (name, email, hashed_password))

            conn.commit()
            conn.close()

            return redirect(url_for('login'))

        except sqlite3.IntegrityError:
            conn.close()
            return render_template(
                'register.html',
                error="This email is already registered."
            )

    return render_template('register.html')


@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        email = request.form.get('email', '').strip().lower()
        password = request.form.get('password', '')

        conn = get_db()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ?",
            (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user['password'], password):
            session['user'] = user['email']
            session['name'] = user['name']
            return redirect(url_for('home'))

        return render_template(
            'login.html',
            error="Invalid email or password."
        )

    return render_template('login.html')


@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))


@app.route('/booking', methods=['GET', 'POST'])
def booking():
    conn = get_db()

    if request.method == 'POST':
        movie = request.form.get('movie')
        showtime = request.form.get('showtime')
        seats = request.form.getlist('seats')

        if not movie or not showtime or not seats:
            conn.close()
            return redirect(url_for(
                'booking',
                movie=movie or 'Dune',
                showtime=showtime or ''
            ))

        try:
            cursor = conn.cursor()

            for seat in seats:
                cursor.execute("""
                    INSERT INTO bookings
                    (movie, showtime, seat, price, user_email)
                    VALUES (?, ?, ?, ?, ?)
                """, (
                    movie,
                    showtime,
                    seat,
                    150,
                    session.get('user')
                ))

            conn.commit()
            booking_id = cursor.lastrowid
            conn.close()

            return render_template(
                'confirmation.html',
                movie=movie,
                showtime=showtime,
                seats=seats,
                total=len(seats) * 150,
                booking_id=booking_id
            )

        except sqlite3.IntegrityError:
            conn.rollback()

            booked = conn.execute("""
                SELECT seat FROM bookings
                WHERE movie=? AND showtime=?
            """, (movie, showtime)).fetchall()

            conn.close()

            return render_template(
                'booking.html',
                movie=movie,
                showtime=showtime,
                booked_seats=[row['seat'] for row in booked],
                error="Some seats are already booked. Select other seats."
            )

    movie = request.args.get('movie', 'Dune')
    showtime = request.args.get('showtime', '')

    booked = conn.execute("""
        SELECT seat FROM bookings
        WHERE movie=? AND showtime=?
    """, (movie, showtime)).fetchall()

    conn.close()

    return render_template(
        'booking.html',
        movie=movie,
        showtime=showtime,
        booked_seats=[row['seat'] for row in booked],
        error=None
    )


@app.route('/history')
def history():
    if 'user' not in session:
        return redirect(url_for('login'))

    conn = get_db()

    bookings = conn.execute("""
        SELECT * FROM bookings
        WHERE user_email = ?
        ORDER BY id DESC
    """, (session['user'],)).fetchall()

    conn.close()

    return render_template('history.html', bookings=bookings)


if __name__ == '__main__':
    create_database()
    app.run(debug=True)