import hashlib
import json
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.db.models import Q
from django.forms import DecimalField

from listings.models import HouseListing


ROOMS = ("bedrooms", "dining_rooms", "balconies", "bathrooms")
PAGE_SIZE = 8
TYPES = dict(HouseListing.HOUSE_TYPES)
FILTERS = {
    'area': {'type': 'string', 'description': 'Area name or address fragment'},
    'types': {'type': 'array', 'items': {'type': 'string', 'enum': list(TYPES)}},
    'min_rent': {'type': 'number', 'description': 'Monthly lower bound in BDT'},
    'max_rent': {'type': 'number', 'description': 'Monthly upper bound in BDT'},
    'min_strict': {'type': 'boolean', 'description': 'Exclude the lower endpoint'},
    'max_strict': {'type': 'boolean', 'description': 'Exclude the upper endpoint'},
}
for room in ROOMS:
    FILTERS[room] = {'type': 'integer', 'description': 'Minimum required count'}


def clean_filter_value(key, value):
    invalid = 'I could not use that search value. Please rephrase your requirements.'
    if key == 'area':
        if not isinstance(value, str) or not 1 <= len(value.strip()) <= 100:
            raise ValueError(invalid)
        return value.strip()
    if key == 'types':
        if not isinstance(value, list) or not 1 <= len(value) <= len(TYPES):
            raise ValueError(invalid)
        for house_type in value:
            if not isinstance(house_type, str) or house_type not in TYPES:
                raise ValueError(invalid)
    elif key in ROOMS:
        if type(value) is not int or not 0 <= value <= 32767:
            raise ValueError(invalid)
    elif key in ('min_strict', 'max_strict'):
        if not isinstance(value, bool):
            raise ValueError(invalid)
    elif key in ('min_rent', 'max_rent'):
        if type(value) not in (int, float):
            raise ValueError(invalid)
        rent_field = DecimalField(min_value=0, max_digits=10, decimal_places=2)
        try:
            return str(rent_field.clean(value))
        except ValidationError as error:
            raise ValueError(invalid) from error
    return value


def validate_filters(args):
    if not isinstance(args, dict) or any(key not in FILTERS for key in args):
        raise ValueError('The assistant requested an unsupported search filter. Please rephrase.')
    criteria = {}
    for key, value in args.items():
        criteria[key] = clean_filter_value(key, value)

    for amount, strict in [('min_rent', 'min_strict'), ('max_rent', 'max_strict')]:
        if amount in criteria:
            criteria.setdefault(strict, False)
        elif criteria.get(strict):
            raise ValueError('Please specify the rent amount for that limit.')
        else:
            criteria.pop(strict, None)

    if 'min_rent' in criteria and 'max_rent' in criteria:
        minimum = Decimal(criteria['min_rent'])
        maximum = Decimal(criteria['max_rent'])
        excludes_endpoint = criteria['min_strict'] or criteria['max_strict']
        if minimum > maximum or (minimum == maximum and excludes_endpoint):
            raise ValueError('That rent range is empty. Please give a new minimum and maximum.')
    return criteria


def listing_facts(page):
    listings = []
    for home in page:
        listings.append({
            'title': home.title,
            'area': home.area,
            'monthly_rent_bdt': str(home.rent),
            'type': home.get_house_type_display(),
            'description': home.description[:350],
            'bedrooms': home.bedrooms,
            'dining_rooms': home.dining_rooms,
            'balconies': home.balconies,
            'bathrooms': home.bathrooms,
        })
    return {'total_matches': page.paginator.count, 'listings': listings}


def fingerprint(facts):
    data = json.dumps(facts, sort_keys=True).encode()
    return hashlib.sha256(data).hexdigest()


def search_listings(criteria):
    listings = HouseListing.objects.filter(status="available", is_reported=False)
    area = criteria.get('area')
    if area:
        listings = listings.filter(Q(area__icontains=area) | Q(address__icontains=area))
    if criteria.get('types'):
        listings = listings.filter(house_type__in=criteria['types'])
    if 'bedrooms' in criteria:
        listings = listings.filter(bedrooms__gte=criteria['bedrooms'])
    if 'dining_rooms' in criteria:
        listings = listings.filter(dining_rooms__gte=criteria['dining_rooms'])
    if 'balconies' in criteria:
        listings = listings.filter(balconies__gte=criteria['balconies'])
    if 'bathrooms' in criteria:
        listings = listings.filter(bathrooms__gte=criteria['bathrooms'])

    if 'min_rent' in criteria:
        if criteria['min_strict']:
            listings = listings.filter(rent__gt=criteria['min_rent'])
        else:
            listings = listings.filter(rent__gte=criteria['min_rent'])
    if 'max_rent' in criteria:
        if criteria['max_strict']:
            listings = listings.filter(rent__lt=criteria['max_rent'])
        else:
            listings = listings.filter(rent__lte=criteria['max_rent'])
    return listings.order_by('rent', 'pk')


def describe(criteria):
    parts = [TYPES[house_type] for house_type in criteria.get('types', [])]
    if 'area' in criteria:
        parts.append(criteria['area'].title())
    if 'min_rent' in criteria:
        label = 'over' if criteria['min_strict'] else 'at least'
        parts.append(f"{label} ৳{criteria['min_rent']}/month")
    if 'max_rent' in criteria:
        label = 'under' if criteria['max_strict'] else 'up to'
        parts.append(f"{label} ৳{criteria['max_rent']}/month")
    for field in ROOMS:
        if field in criteria:
            parts.append(f"{field.replace('_', ' ')} ≥ {criteria[field]}")
    return ' · '.join(parts) or 'All available homes'
