#!/usr/bin/env python3
"""Generate synthetic sample data for MatchCraft.

Produces three CSV files with deliberately seeded duplicates:
  - crm_messy.csv: ~2000 customer records with ~150 duplicate pairs
  - vendor_list_a.csv: ~800 vendor records (cleaner)
  - vendor_list_b.csv: ~600 vendor records (~200 overlapping with list A)

Run:
    python generate_sample_data.py [--output-dir ./] [--seed 42]
"""

import argparse
import random
import string
from pathlib import Path

# --- Name data ---------------------------------------------------------------

FIRST_NAMES = [
    "James", "Mary", "John", "Patricia", "Robert", "Jennifer", "Michael",
    "Linda", "William", "Elizabeth", "David", "Barbara", "Richard", "Susan",
    "Joseph", "Jessica", "Thomas", "Sarah", "Charles", "Karen", "Christopher",
    "Lisa", "Daniel", "Nancy", "Matthew", "Betty", "Anthony", "Margaret",
    "Mark", "Sandra", "Donald", "Ashley", "Steven", "Dorothy", "Paul",
    "Kimberly", "Andrew", "Emily", "Joshua", "Donna", "Kenneth", "Michelle",
    "Kevin", "Carol", "Brian", "Amanda", "George", "Melissa", "Timothy",
    "Deborah", "Ronald", "Stephanie", "Edward", "Rebecca", "Jason", "Sharon",
    "Jeffrey", "Laura", "Ryan", "Cynthia", "Jacob", "Kathleen", "Gary",
    "Amy", "Nicholas", "Angela", "Eric", "Shirley", "Jonathan", "Anna",
    "Stephen", "Brenda", "Larry", "Pamela", "Justin", "Emma", "Scott",
    "Nicole", "Brandon", "Helen", "Benjamin", "Samantha", "Samuel", "Katherine",
    "Raymond", "Christine", "Gregory", "Debra", "Frank", "Rachel", "Alexander",
    "Carolyn", "Patrick", "Janet", "Jack", "Catherine", "Dennis", "Maria",
]

LAST_NAMES = [
    "Smith", "Johnson", "Williams", "Brown", "Jones", "Garcia", "Miller",
    "Davis", "Rodriguez", "Martinez", "Hernandez", "Lopez", "Gonzalez",
    "Wilson", "Anderson", "Thomas", "Taylor", "Moore", "Jackson", "Martin",
    "Lee", "Perez", "Thompson", "White", "Harris", "Sanchez", "Clark",
    "Ramirez", "Lewis", "Robinson", "Walker", "Young", "Allen", "King",
    "Wright", "Scott", "Torres", "Nguyen", "Hill", "Flores", "Green",
    "Adams", "Nelson", "Baker", "Hall", "Rivera", "Campbell", "Mitchell",
    "Carter", "Roberts", "Gomez", "Phillips", "Evans", "Turner", "Diaz",
    "Parker", "Cruz", "Edwards", "Collins", "Reyes", "Stewart", "Morris",
    "Morales", "Murphy", "Cook", "Rogers", "Gutierrez", "Ortiz", "Morgan",
    "Cooper", "Peterson", "Bailey", "Reed", "Kelly", "Howard", "Ramos",
    "Kim", "Cox", "Ward", "Richardson", "Watson", "Brooks", "Chavez",
    "Wood", "James", "Bennett", "Gray", "Mendoza", "Ruiz", "Hughes",
    "Price", "Alvarez", "Castillo", "Sanders", "Patel", "Myers", "Long",
    "Ross", "Foster", "Jimenez", "Powell",
]

NICKNAMES = {
    "James": ["Jim", "Jimmy", "J."],
    "Robert": ["Bob", "Rob", "Bobby"],
    "William": ["Bill", "Will", "Billy", "Wm."],
    "Richard": ["Rick", "Dick", "Rich"],
    "Joseph": ["Joe", "Joey"],
    "Thomas": ["Tom", "Tommy"],
    "Christopher": ["Chris"],
    "Michael": ["Mike", "Mikey"],
    "Daniel": ["Dan", "Danny"],
    "Matthew": ["Matt"],
    "Anthony": ["Tony"],
    "Steven": ["Steve"],
    "Kenneth": ["Ken", "Kenny"],
    "Nicholas": ["Nick"],
    "Jonathan": ["Jon"],
    "Benjamin": ["Ben"],
    "Timothy": ["Tim"],
    "Jennifer": ["Jen", "Jenny"],
    "Elizabeth": ["Liz", "Beth", "Lizzy"],
    "Patricia": ["Pat", "Patty"],
    "Katherine": ["Kate", "Katie", "Kathy", "Cathy"],
    "Catherine": ["Cathy", "Cat", "Kate"],
    "Margaret": ["Peggy", "Maggie", "Meg"],
    "Jessica": ["Jess"],
    "Kimberly": ["Kim"],
    "Stephanie": ["Steph"],
    "Rebecca": ["Becky"],
    "Samantha": ["Sam"],
}

COMPANIES = [
    "ABC Corporation", "Acme Industries", "Global Solutions Inc", "TechVista LLC",
    "Premier Services", "Sunrise Healthcare", "Pacific Ventures", "Atlantic Partners",
    "Summit Financial", "Valley Enterprises", "Metro Design Group",
    "Redwood Consulting", "Pinnacle Systems", "Horizon Technologies",
    "Blue Sky Media", "Iron Bridge Capital", "Silver Creek Software",
    "Golden Gate Logistics", "Crystal Clear Analytics", "Emerald Coast Trading",
    "Diamond Point Energy", "Sapphire Innovations", "Copper Mountain Partners",
    "Jade River Solutions", "Onyx Strategic Group", "Pearl Harbor Systems",
    "Ruby Digital", "Topaz Wealth Management", "Amber Security Services",
    "Cobalt Engineering", "Platinum Health", "Titanium Manufacturing",
    "Carbon Solutions", "Quantum Dynamics", "Vector Analytics",
    "Apex Business Services", "Zenith Enterprises", "Meridian Group",
    "Keystone Industries", "Cornerstone Consulting",
]

STREETS = [
    "Main Street", "Oak Avenue", "Elm Street", "Maple Drive", "Pine Road",
    "Cedar Lane", "Birch Court", "Walnut Boulevard", "Cherry Way",
    "Spruce Circle", "Willow Place", "Ash Street", "Poplar Drive",
    "Hickory Lane", "Sycamore Avenue", "Chestnut Road", "Magnolia Way",
    "Redwood Drive", "Cypress Street", "Juniper Circle", "Park Avenue",
    "Broadway", "Washington Street", "Lincoln Boulevard", "Jefferson Drive",
    "Adams Lane", "Madison Court", "Monroe Place", "Jackson Street",
    "Harrison Avenue", "Franklin Road", "Highland Drive", "Lakeview Lane",
    "Riverside Drive", "Sunset Boulevard", "Meadow Lane", "Forest Drive",
    "Valley Road", "Mountain View", "Ocean Drive",
]

CITIES = [
    ("New York", "NY", "10001"), ("Los Angeles", "CA", "90001"),
    ("Chicago", "IL", "60601"), ("Houston", "TX", "77001"),
    ("Phoenix", "AZ", "85001"), ("Philadelphia", "PA", "19101"),
    ("San Antonio", "TX", "78201"), ("San Diego", "CA", "92101"),
    ("Dallas", "TX", "75201"), ("San Jose", "CA", "95101"),
    ("Austin", "TX", "78701"), ("Jacksonville", "FL", "32099"),
    ("Fort Worth", "TX", "76101"), ("Columbus", "OH", "43085"),
    ("Charlotte", "NC", "28201"), ("Indianapolis", "IN", "46201"),
    ("San Francisco", "CA", "94102"), ("Seattle", "WA", "98101"),
    ("Denver", "CO", "80201"), ("Nashville", "TN", "37201"),
    ("Portland", "OR", "97201"), ("Las Vegas", "NV", "89101"),
    ("Memphis", "TN", "38101"), ("Louisville", "KY", "40201"),
    ("Baltimore", "MD", "21201"), ("Milwaukee", "WI", "53201"),
    ("Albuquerque", "NM", "87101"), ("Tucson", "AZ", "85701"),
    ("Fresno", "CA", "93701"), ("Sacramento", "CA", "95814"),
    ("Atlanta", "GA", "30301"), ("Miami", "FL", "33101"),
    ("Boston", "MA", "02101"), ("Minneapolis", "MN", "55401"),
    ("Tampa", "FL", "33601"), ("Cleveland", "OH", "44101"),
]

DOMAINS = [
    "gmail.com", "yahoo.com", "outlook.com", "hotmail.com",
    "aol.com", "icloud.com", "protonmail.com", "mail.com",
]


# --- Perturbation functions ---------------------------------------------------

def typo(s, rng):
    """Introduce a 1-2 character typo."""
    if len(s) < 2:
        return s
    s_list = list(s)
    pos = rng.randint(0, len(s_list) - 1)
    action = rng.choice(["swap", "delete", "insert", "replace"])
    if action == "swap" and pos < len(s_list) - 1:
        s_list[pos], s_list[pos + 1] = s_list[pos + 1], s_list[pos]
    elif action == "delete":
        s_list.pop(pos)
    elif action == "insert":
        s_list.insert(pos, rng.choice(string.ascii_lowercase))
    elif action == "replace":
        s_list[pos] = rng.choice(string.ascii_lowercase)
    return "".join(s_list)


def phone_format(digits, rng):
    """Format a 10-digit phone string in different ways."""
    fmt = rng.choice(["dashes", "dots", "parens", "raw", "spaces"])
    if fmt == "dashes":
        return f"{digits[:3]}-{digits[3:6]}-{digits[6:]}"
    elif fmt == "dots":
        return f"{digits[:3]}.{digits[3:6]}.{digits[6:]}"
    elif fmt == "parens":
        return f"({digits[:3]}) {digits[3:6]}-{digits[6:]}"
    elif fmt == "spaces":
        return f"{digits[:3]} {digits[3:6]} {digits[6:]}"
    return digits


def address_variation(street, rng):
    """Create address format variations."""
    replacements = {
        "Street": ["St", "St.", "Str"],
        "Avenue": ["Ave", "Ave.", "Av"],
        "Drive": ["Dr", "Dr."],
        "Road": ["Rd", "Rd."],
        "Lane": ["Ln", "Ln."],
        "Boulevard": ["Blvd", "Blvd."],
        "Court": ["Ct", "Ct."],
        "Circle": ["Cir"],
        "Place": ["Pl", "Pl."],
        "Way": ["Wy"],
    }
    for full, abbrevs in replacements.items():
        if full in street:
            return street.replace(full, rng.choice(abbrevs))
    return street


def company_variation(name, rng):
    """Create company name variations."""
    variations = []
    if "Corporation" in name:
        variations.extend([
            name.replace("Corporation", "Corp"),
            name.replace("Corporation", "Corp."),
        ])
    if "Inc" in name:
        variations.extend([
            name.replace("Inc", "Incorporated"),
            name.replace("Inc", "Inc."),
        ])
    if "LLC" in name:
        variations.extend([
            name.replace("LLC", "L.L.C."),
            name.replace("LLC", ""),
        ])
    # Add initial-based abbreviation
    words = name.replace(".", "").split()
    if len(words) >= 2:
        initials = ".".join(w[0] for w in words if w[0].isupper()) + "."
        variations.append(initials)

    if variations:
        return rng.choice(variations).strip()
    return name


def date_shift(date_str, rng, max_days=5):
    """Shift a date by a small number of days."""
    year, month, day = date_str.split("-")
    day_int = int(day) + rng.randint(-max_days, max_days)
    day_int = max(1, min(28, day_int))  # Keep it safe
    return f"{year}-{month}-{day_int:02d}"


def transpose_digits(digits, rng):
    """Transpose two adjacent digits."""
    if len(digits) < 2:
        return digits
    d = list(digits)
    pos = rng.randint(0, len(d) - 2)
    d[pos], d[pos + 1] = d[pos + 1], d[pos]
    return "".join(d)


# --- Record generation --------------------------------------------------------

def generate_base_record(rng, with_company=True):
    """Generate a single clean base record."""
    first = rng.choice(FIRST_NAMES)
    last = rng.choice(LAST_NAMES)
    city, state, zip_base = rng.choice(CITIES)
    street_num = rng.randint(100, 9999)
    street = rng.choice(STREETS)
    phone_digits = "".join([str(rng.randint(0, 9)) for _ in range(10)])
    local = f"{first.lower()}.{last.lower()}{rng.randint(1, 99)}"
    domain = rng.choice(DOMAINS)
    year = rng.randint(2018, 2024)
    month = rng.randint(1, 12)
    day = rng.randint(1, 28)

    rec = {
        "first_name": first,
        "last_name": last,
        "email": f"{local}@{domain}",
        "phone": phone_format(phone_digits, rng),
        "street_address": f"{street_num} {street}",
        "city": city,
        "state": state,
        "zip_code": zip_base,
        "signup_date": f"{year}-{month:02d}-{day:02d}",
    }
    if with_company:
        rec["company"] = rng.choice(COMPANIES)
    return rec, phone_digits


def make_duplicate(rec, phone_digits, rng):
    """Create a messy duplicate of a record with various perturbations."""
    dup = dict(rec)

    # Apply 2-4 random perturbation types
    perturbations = [
        "typo_first", "typo_last", "nickname", "phone_format",
        "phone_transpose", "address_format", "missing_email",
        "missing_phone", "state_format", "zip_plus4",
        "company_variation", "date_shift", "different_domain",
        "city_typo",
    ]

    n_perturb = rng.randint(2, 4)
    chosen = rng.sample(perturbations, min(n_perturb, len(perturbations)))

    for p in chosen:
        if p == "typo_first":
            dup["first_name"] = typo(dup["first_name"], rng)
        elif p == "typo_last":
            dup["last_name"] = typo(dup["last_name"], rng)
        elif p == "nickname":
            nicks = NICKNAMES.get(rec["first_name"], [])
            if nicks:
                dup["first_name"] = rng.choice(nicks)
        elif p == "phone_format":
            dup["phone"] = phone_format(phone_digits, rng)
        elif p == "phone_transpose":
            dup["phone"] = phone_format(transpose_digits(phone_digits, rng), rng)
        elif p == "address_format":
            dup["street_address"] = address_variation(dup["street_address"], rng)
        elif p == "missing_email":
            dup["email"] = ""
        elif p == "missing_phone":
            dup["phone"] = ""
        elif p == "state_format":
            # Toggle between abbreviation and full name
            state_map = {
                "NY": "New York", "CA": "California", "TX": "Texas",
                "IL": "Illinois", "AZ": "Arizona", "PA": "Pennsylvania",
                "FL": "Florida", "OH": "Ohio", "NC": "North Carolina",
                "IN": "Indiana", "WA": "Washington", "CO": "Colorado",
                "TN": "Tennessee", "OR": "Oregon", "NV": "Nevada",
                "KY": "Kentucky", "MD": "Maryland", "WI": "Wisconsin",
                "NM": "New Mexico", "GA": "Georgia", "MA": "Massachusetts",
                "MN": "Minnesota",
            }
            if dup["state"] in state_map:
                dup["state"] = state_map[dup["state"]]
        elif p == "zip_plus4":
            dup["zip_code"] = f"{dup['zip_code']}-{rng.randint(1000, 9999)}"
        elif p == "company_variation" and "company" in dup:
            dup["company"] = company_variation(dup["company"], rng)
        elif p == "date_shift":
            dup["signup_date"] = date_shift(dup["signup_date"], rng)
        elif p == "different_domain":
            local = dup["email"].split("@")[0] if "@" in dup["email"] else ""
            if local:
                dup["email"] = f"{local}@{rng.choice(DOMAINS)}"
        elif p == "city_typo":
            dup["city"] = typo(dup["city"], rng)

    return dup


# --- CRM data generation -----------------------------------------------------

def generate_crm_data(rng, n_records=2000, n_duplicate_pairs=150):
    """Generate CRM data with seeded duplicates."""
    records = []
    n_unique = n_records - n_duplicate_pairs

    # Generate unique records
    for _ in range(n_unique):
        rec, _ = generate_base_record(rng, with_company=True)
        records.append(rec)

    # Generate duplicate pairs
    for _ in range(n_duplicate_pairs):
        rec, phone_digits = generate_base_record(rng, with_company=True)
        dup = make_duplicate(rec, phone_digits, rng)
        records.append(rec)
        records.append(dup)

    # Shuffle
    rng.shuffle(records)
    return records


# --- Vendor data generation ---------------------------------------------------

def generate_vendor_data(rng, n_a=800, n_b=600, n_overlap=200):
    """Generate two vendor lists with overlapping entries."""
    # Generate overlapping base records
    overlap_records = []
    for _ in range(n_overlap):
        rec, phone_digits = generate_base_record(rng, with_company=True)
        overlap_records.append((rec, phone_digits))

    # Vendor list A: clean format
    list_a = []
    for rec, _ in overlap_records:
        list_a.append({
            "vendor_name": rec["company"],
            "contact_first": rec["first_name"],
            "contact_last": rec["last_name"],
            "vendor_email": rec["email"],
            "vendor_phone": rec["phone"],
            "address": rec["street_address"],
            "city": rec["city"],
            "state": rec["state"],
            "zip": rec["zip_code"],
        })

    # Fill remaining list A with unique vendors
    for _ in range(n_a - n_overlap):
        rec, _ = generate_base_record(rng, with_company=True)
        list_a.append({
            "vendor_name": rec["company"],
            "contact_first": rec["first_name"],
            "contact_last": rec["last_name"],
            "vendor_email": rec["email"],
            "vendor_phone": rec["phone"],
            "address": rec["street_address"],
            "city": rec["city"],
            "state": rec["state"],
            "zip": rec["zip_code"],
        })

    # Vendor list B: different column names, messier data
    list_b = []
    for rec, phone_digits in overlap_records:
        dup = make_duplicate(rec, phone_digits, rng)
        list_b.append({
            "company": dup.get("company", rec["company"]),
            "first_name": dup["first_name"],
            "last_name": dup["last_name"],
            "email": dup["email"],
            "contact_phone": dup["phone"],
            "street": dup["street_address"],
            "city": dup["city"],
            "st": dup["state"],
            "postal_code": dup["zip_code"],
        })

    # Fill remaining list B with unique vendors
    for _ in range(n_b - n_overlap):
        rec, _ = generate_base_record(rng, with_company=True)
        list_b.append({
            "company": rec["company"],
            "first_name": rec["first_name"],
            "last_name": rec["last_name"],
            "email": rec["email"],
            "contact_phone": rec["phone"],
            "street": rec["street_address"],
            "city": rec["city"],
            "st": rec["state"],
            "postal_code": rec["zip_code"],
        })

    rng.shuffle(list_a)
    rng.shuffle(list_b)
    return list_a, list_b


# --- Main ---------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(
        description="Generate synthetic sample data for MatchCraft.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=(
            "Examples:\n"
            "  python generate_sample_data.py\n"
            "  python generate_sample_data.py --output-dir ./data --seed 123\n"
        ),
    )
    parser.add_argument(
        "--output-dir", type=str, default=".",
        help="Directory where CSV files will be written (default: current dir)",
    )
    parser.add_argument(
        "--seed", type=int, default=42,
        help="Random seed for reproducibility (default: 42)",
    )
    parser.add_argument(
        "--crm-records", type=int, default=2000,
        help="Total CRM records to generate (default: 2000)",
    )
    parser.add_argument(
        "--crm-duplicates", type=int, default=150,
        help="Number of duplicate pairs to seed in CRM data (default: 150)",
    )
    args = parser.parse_args()

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    rng = random.Random(args.seed)

    # Generate CRM data
    print(f"Generating CRM data ({args.crm_records} records, "
          f"{args.crm_duplicates} duplicate pairs)...")
    crm = generate_crm_data(rng, args.crm_records, args.crm_duplicates)

    crm_path = output_dir / "crm_messy.csv"
    _write_csv(crm, crm_path)
    print(f"  Written: {crm_path} ({len(crm)} rows)")

    # Generate vendor lists
    print("Generating vendor lists...")
    list_a, list_b = generate_vendor_data(rng)

    a_path = output_dir / "vendor_list_a.csv"
    b_path = output_dir / "vendor_list_b.csv"
    _write_csv(list_a, a_path)
    _write_csv(list_b, b_path)
    print(f"  Written: {a_path} ({len(list_a)} rows)")
    print(f"  Written: {b_path} ({len(list_b)} rows)")
    print("Done.")


def _write_csv(records, path):
    """Write a list of dicts to a CSV file."""
    if not records:
        return
    import csv

    fieldnames = list(records[0].keys())
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(records)


if __name__ == "__main__":
    main()
