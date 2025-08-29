# seed_db.py
import os
import django
import random
from datetime import datetime, timedelta

# Setup Django environment
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "alx_backend_graphql_crm.settings")
django.setup()

from crm.models import Customer, Product, Order

# Clear existing data (optional, useful for dev)
Order.objects.all().delete()
Customer.objects.all().delete()
Product.objects.all().delete()

# Seed Customers
customers_data = [
    {"name": "Alice", "email": "alice@example.com", "phone": "+1234567890"},
    {"name": "Bob", "email": "bob@example.com", "phone": "123-456-7890"},
    {"name": "Charlie", "email": "charlie@example.com"},
]

customers = []
for data in customers_data:
    customer = Customer.objects.create(**data)
    customers.append(customer)
print(f"Seeded {len(customers)} customers.")

# Seed Products
products_data = [
    {"name": "Product A", "price": 50.0},
    {"name": "Product B", "price": 100.0},
    {"name": "Product C", "price": 25.5},
]

products = []
for data in products_data:
    product = Product.objects.create(**data)
    products.append(product)
print(f"Seeded {len(products)} products.")

# Seed Orders
for _ in range(5):
    customer = random.choice(customers)
    selected_products = random.sample(products, k=random.randint(1, len(products)))
    order = Order.objects.create(
        customer=customer,
        order_date=datetime.now() - timedelta(days=random.randint(0, 30))
    )
    order.products.set(selected_products)
    order.total_amount = sum(p.price for p in selected_products)
    order.save()

print("Seeded 5 random orders.")
print("Database seeding complete!")
