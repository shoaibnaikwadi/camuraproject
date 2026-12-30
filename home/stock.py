
from collections import defaultdict

from django.core.exceptions import ValidationError
from django.db import transaction

from .models import Order, OrderItem, Product, ComboComponent


@transaction.atomic
def deduct_order_stock(order):
    """
    Deduct stock exactly once and save the exact allocation.

    Single product:
        Deduct its own stock.

    Combo product:
        Deduct the stock of each included component.

    The allocation snapshot is saved for future restoration.
    """

    locked_order = (
        Order.objects
        .select_for_update()
        .get(pk=order.pk)
    )

    if locked_order.stock_deducted:
        return locked_order

    if locked_order.stock_restored:
        raise ValidationError(
            "Stock has already been restored for this order."
        )

    order_items = list(
        OrderItem.objects
        .filter(order=locked_order)
        .select_related("product")
    )

    if not order_items:
        raise ValidationError(
            "Cannot deduct stock because this order has no items."
        )

    required_stock = defaultdict(int)

    for item in order_items:
        product = item.product

        if not product:
            raise ValidationError(
                "An order item is missing its product."
            )

        if item.quantity < 1:
            raise ValidationError(
                f"Invalid quantity for {product.name}."
            )

        if product.product_type == Product.ProductType.SINGLE:

            required_stock[product.pk] += item.quantity

        elif product.product_type == Product.ProductType.COMBO:

            components = list(
                ComboComponent.objects
                .select_for_update()
                .filter(combo_id=product.pk)
                .order_by("component_id")
                .values_list("component_id", "quantity")
            )

            if not components:
                raise ValidationError(
                    f"The combo '{product.name}' has no components."
                )

            for component_id, component_quantity in components:

                if component_quantity < 1:
                    raise ValidationError(
                        f"Invalid component quantity in '{product.name}'."
                    )

                required_stock[component_id] += (
                    component_quantity * item.quantity
                )

        else:
            raise ValidationError(
                f"Unknown product type for '{product.name}'."
            )

    # Lock inventory rows in a consistent order.
    products = list(
        Product.objects
        .select_for_update()
        .filter(pk__in=required_stock.keys())
        .order_by("pk")
    )

    products_by_id = {
        product.pk: product for product in products
    }

    # Validate all inventory before making changes.
    for product_id, required_quantity in required_stock.items():

        product = products_by_id.get(product_id)

        if product is None:
            raise ValidationError(
                "A product required by this order no longer exists."
            )

        if product.stock < required_quantity:
            raise ValidationError(
                f"Insufficient stock for '{product.name}'. "
                f"Available: {product.stock}; "
                f"required: {required_quantity}."
            )

    # Deduct inventory.
    for product_id, required_quantity in required_stock.items():

        product = products_by_id[product_id]

        product.stock -= required_quantity

        product.save(
            update_fields=["stock", "updated_at"]
        )

    # Save the exact allocation using JSON-compatible string keys.
    locked_order.stock_deduction_details = {
        str(product_id): quantity
        for product_id, quantity in required_stock.items()
    }

    locked_order.stock_deducted = True

    locked_order.save(
        update_fields=[
            "stock_deducted",
            "stock_deduction_details",
        ]
    )

    return locked_order


@transaction.atomic
def restore_order_stock(order):
    """
    Restore the exact stock deducted for a cancelled order.

    Does not reset stock_deducted.
    Uses stock_restored to prevent duplicate restoration.
    """

    locked_order = (
        Order.objects
        .select_for_update()
        .get(pk=order.pk)
    )

    if locked_order.order_status != "Cancelled":
        raise ValidationError(
            "Stock can only be restored for cancelled orders."
        )

    if locked_order.stock_restored:
        return locked_order

    # Pending online orders may not have deducted stock.
    if not locked_order.stock_deducted:
        return locked_order

    allocation = locked_order.stock_deduction_details

    # Do not guess historical combo allocations.
    if not allocation:
        raise ValidationError(
            "Stock allocation details are unavailable for this order. "
            "Manual inventory verification is required."
        )

    try:
        required_stock = {
            int(product_id): int(quantity)
            for product_id, quantity in allocation.items()
        }
    except (TypeError, ValueError):
        raise ValidationError(
            "Invalid stock allocation data. "
            "Manual inventory verification is required."
        )

    if not required_stock or any(
        quantity < 1
        for quantity in required_stock.values()
    ):
        raise ValidationError(
            "Invalid stock allocation quantities."
        )

    # Lock all affected inventory rows.
    products = list(
        Product.objects
        .select_for_update()
        .filter(pk__in=required_stock.keys())
        .order_by("pk")
    )

    products_by_id = {
        product.pk: product for product in products
    }

    # Validate every product before restoring anything.
    for product_id in required_stock:

        if product_id not in products_by_id:
            raise ValidationError(
                f"Product ID {product_id} no longer exists. "
                "Manual inventory verification is required."
            )

    # Restore the exact quantities originally deducted.
    for product_id, quantity in required_stock.items():

        product = products_by_id[product_id]

        product.stock += quantity

        product.save(
            update_fields=["stock", "updated_at"]
        )

    locked_order.stock_restored = True

    locked_order.save(
        update_fields=["stock_restored"]
    )

    return locked_order
