import os
from flask import Flask, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from minio import Minio

app = Flask(__name__)

# ✅ SAFE: Store DB ONLY inside container (no host mapping)
BLOCK_STORAGE_PATH = "/mnt/block_volume/ecommerce.db"

app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{BLOCK_STORAGE_PATH}'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
db = SQLAlchemy(app)

# ✅ MinIO configuration using environment variables
minio_client = Minio(
    os.getenv("MINIO_ENDPOINT", "minio:9000"),  # use service name in Docker
    access_key=os.getenv("MINIO_ROOT_USER", "admin_user"),
    secret_key=os.getenv("MINIO_ROOT_PASSWORD", "admin_password"),
    secure=False
)

# ✅ Database Model
class Product(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(80), nullable=False)
    price = db.Column(db.Float, nullable=False)
    image_name = db.Column(db.String(120))

# ✅ Home Route
@app.route('/')
def home():
    return "E-commerce Lab is Running! Send POST request to /product"

# ✅ Add Product Route
@app.route('/product', methods=['POST'])
def add_product():
    name = request.form.get('name')
    price = request.form.get('price')
    image = request.files.get('image')

    if not image:
        return jsonify({"error": "No image uploaded"}), 400

    # ✅ Save file temporarily inside container
    temp_path = os.path.join("/tmp", image.filename)
    image.save(temp_path)

    try:
        # ✅ MinIO Object Storage
        bucket = "cs268"

        if not minio_client.bucket_exists(bucket):
            minio_client.make_bucket(bucket)

        # Upload file with metadata
        minio_client.fput_object(
            bucket,
            image.filename,
            temp_path,
            metadata={
                "x-amz-meta-product-name": str(name),
                "x-amz-meta-product-price": str(price)
            }
        )

        # ✅ Block Storage (SQLite DB)
        new_product = Product(
            name=name,
            price=price,
            image_name=image.filename
        )

        db.session.add(new_product)
        db.session.commit()

    finally:
        # ✅ Clean temporary file
        if os.path.exists(temp_path):
            os.remove(temp_path)

    return jsonify({
        "status": "success",
        "message": "Data stored in Block (SQLite) and Object (MinIO)"
    })

# ✅ Run App
if __name__ == '__main__':
    with app.app_context():
        db.create_all()

    print("Running on http://0.0.0.0:5000")
    app.run(host='0.0.0.0', port=5000)