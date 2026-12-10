from decimal import Decimal

from django.db.models import F, Q
from django.db.models.functions import Abs

from .models import HouseListing


def similar_homes(listing):
    homes = HouseListing.objects.filter(
        house_type=listing.house_type, status='available', is_reported=False,
    ).exclude(pk=listing.pk).exclude(report__is_resolved=False)

    rent_margin = listing.rent * Decimal('0.20')
    homes = homes.annotate(
        same_area=Q(area__iexact=listing.area),
        similar_rent=Q(rent__range=(listing.rent - rent_margin, listing.rent + rent_margin)),
        rent_difference=Abs(F('rent') - listing.rent),
    )
    order = ['-same_area', '-similar_rent']
    if listing.bedrooms is not None:
        homes = homes.annotate(bedroom_difference=Abs(F('bedrooms') - listing.bedrooms))
        order.append(F('bedroom_difference').asc(nulls_last=True))
    return homes.order_by(*order, 'rent_difference', 'pk').prefetch_related('images')[:3]
