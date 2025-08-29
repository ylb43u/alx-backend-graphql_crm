import graphene
import re
from crm.models import Customer, Product, Order
from django.db import transaction
import datetime
from graphene_django.filter import DjangoFilterConnectionField
from graphene_django import DjangoObjectType
from crm.filters import CustomerFilter, ProductFilter, OrderFilter



class ProductFilterInput(graphene.InputObjectType):
    price_gte = graphene.Float()
    price_lte = graphene.Float()
    stock_gte = graphene.Int()
    stock_lte = graphene.Int()

class ProductType(DjangoObjectType):
    class Meta:
        model = Product
        fields = ("id", "name", "price")
        interfaces = (graphene.relay.Node,)

class CustomerType(DjangoObjectType):
    class Meta:
        model = Customer
        fields = ("id", "name", "email", "phone", "created_at", "updated_at")
        interfaces = (graphene.relay.Node,)

class OrderType(DjangoObjectType):
    class Meta:
        model = Order
        fields = ("id", "customer", "products", "total_amount", "order_date")
        interfaces = (graphene.relay.Node,)


class CreateCustomer(graphene.Mutation):
    #output fields
    customer = graphene.Field(CustomerType)
    success = graphene.Boolean()
    message = graphene.String()

    #input fields
    class Arguments:
        name = graphene.String(required=True)
        email = graphene.String(required=True)
        phone = graphene.String()

    def mutate(self, info, name, email, phone=None):
        # Validate email uniqueness
        if Customer.objects.filter(email=email).exists():
            return CreateCustomer(
                customer=None,
                success=False,
                message="Email already exists."
            )

        # Validate phone format if provided
        if phone:
            phone_pattern = re.compile(r'^(\+\d{10,15}|\d{3}-\d{3}-\d{4})$')
            if not phone_pattern.match(phone):
                return CreateCustomer(
                    customer=None,
                    success=False,
                    message="Phone number format is invalid."
                )
        # Create customer
        customer = Customer(name=name, email=email, phone=phone)
        customer.save()

        #when returning the mutation result it should be an instance of the mutation class
        return CreateCustomer(
            customer=customer,
            success=True,
            message="Customer created successfully."
        )

# Input type for a single customer
class CustomerInput(graphene.InputObjectType):
    name = graphene.String(required=True)
    email = graphene.String(required=True)
    phone = graphene.String()

# Bulk Create Mutation
class BulkCreateCustomers(graphene.Mutation):
    created_customers = graphene.List(CustomerType)
    errors = graphene.List(graphene.String)

    class Arguments:
        customers = graphene.List(CustomerInput, required=True)

    def mutate(self, info, customers):
        created = []
        errors = []

        # Use atomic transaction to ensure integrity
        with transaction.atomic():
            for i, c_data in enumerate(customers):
                name = c_data.name
                email = c_data.email
                phone = c_data.phone

                # Validate email uniqueness
                if Customer.objects.filter(email=email).exists():
                    errors.append(f"Row {i+1}: Email '{email}' already exists.")
                    continue

                # Validate phone format if provided
                if phone:
                    phone_pattern = re.compile(r'^(\+\d{10,15}|\d{3}-\d{3}-\d{4})$')
                    if not phone_pattern.match(phone):
                        errors.append(f"Row {i+1}: Phone '{phone}' format invalid.")
                        continue

                # Save valid customer
                customer = Customer(name=name, email=email, phone=phone)
                customer.save()
                created.append(customer)

        return BulkCreateCustomers(created_customers=created, errors=errors)

class CreateProduct(graphene.Mutation):
    # Define output fields
    product = graphene.Field(ProductType)
    success = graphene.Boolean()
    message = graphene.String()

    # Define input fields
    class Arguments:
        name = graphene.String(required=True)
        price = graphene.Float(required=True)
        stock = graphene.Int()

    def mutate(self, info, name, price, stock=0):
        # Validate price
        if price <= 0:
            return CreateProduct(
                product=None,
                success=False,
                message="Price must be a positive value."
            )

        # Validate stock
        if stock < 0:
            return CreateProduct(
                product=None,
                success=False,
                message="Stock cannot be negative."
            )

        # Create product
        product = Product(name=name, price=price, stock=stock)
        product.save()

        return CreateProduct(
            product=product,
            success=True,
            message="Product created successfully."
        )


class CreateOrder(graphene.Mutation):
    order = graphene.Field(OrderType)
    success = graphene.Boolean()
    message = graphene.String()

    class Arguments:
        customer_id = graphene.ID(required=True)
        product_ids = graphene.List(graphene.ID, required=True)
        order_date = graphene.DateTime(required=False)

    def mutate(self, info, customer_id, product_ids, order_date=None):
        # Validate customer
        try:
            customer = Customer.objects.get(id=customer_id)
        except Customer.DoesNotExist:
            return CreateOrder(order=None, success=False, message="Invalid customer ID.")

        # Validate products
        products = []
        for pid in product_ids:
            try:
                product = Product.objects.get(id=pid)
                products.append(product)
            except Product.DoesNotExist:
                return CreateOrder(order=None, success=False, message=f"Invalid product ID: {pid}")

        if not products:
            return CreateOrder(order=None, success=False, message="At least one product must be selected.")

        # Set order date
        order_date = order_date or datetime.datetime.now()

        # Create order in transaction
        with transaction.atomic():
            order = Order(customer=customer, order_date=order_date)
            order.save()
            order.products.set(products)

            # Calculate total amount
            total = sum([p.price for p in products])
            order.total_amount = total
            order.save()

        return CreateOrder(order=order, success=True, message="Order created successfully.")

class Mutation(graphene.ObjectType):
    create_customer = CreateCustomer.Field()
    bulk_create_customers = BulkCreateCustomers.Field()
    create_product = CreateProduct.Field()
    create_order = CreateOrder.Field()

# Queries with filters
class Query(graphene.ObjectType):
    all_products = DjangoFilterConnectionField(ProductType, filter=ProductFilterInput(),filterset_class=ProductFilter)
    all_customers = DjangoFilterConnectionField(CustomerType, filterset_class=CustomerFilter)
    all_orders = DjangoFilterConnectionField(OrderType, filterset_class=OrderFilter)

    customer = graphene.relay.Node.Field(CustomerType)
    product = graphene.relay.Node.Field(ProductType)
    order = graphene.relay.Node.Field(OrderType)


    def resolve_all_products(self, info, filter=None):
        qs = Product.objects.all()

        # Use django-filter manually
        if filter:
            data = {}
            if filter.price_gte is not None:
                data['price_gte'] = filter.price_gte
            if filter.price_lte is not None:
                data['price_lte'] = filter.price_lte
            if filter.stock_gte is not None:
                data['stock_gte'] = filter.stock_gte
            if filter.stock_lte is not None:
                data['stock_lte'] = filter.stock_lte

            qs = ProductFilter(data=data, queryset=qs).qs

        return qs