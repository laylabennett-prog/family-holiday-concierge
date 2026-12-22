"""100% fictional restaurant directory for Family Holiday Concierge (v1).

All venue names, neighbourhoods, and dishes below are synthetic demo data.
Lisbon intentionally includes one meat-only venue ('The Brass Spit Grillhouse')
so vegetarian filtering can be verified reliably.
"""

from .schemas import Restaurant

FICTIONAL_RESTAURANTS: tuple[Restaurant, ...] = (
    # --- Lisbon (3 venues, including 1 meat-only venue) ---
    Restaurant(
        name="Tilework Bistro",
        city="lisbon",
        neighbourhood="Harbour Steps",
        price_tier="budget",
        supported_diets=["vegetarian", "non_vegetarian"],
        vegetarian_dishes=[
            "Warm Lentil and Tomato Stew",
            "Grilled Halloumi Flatbread",
        ],
        vegan_dishes=[],
        non_vegetarian_dishes=[
            "Mini Beef Meatballs with Mash",
            "Mild Prawn Noodle Bowl",
        ],
        kid_friendly_notes=(
            "Half-portion children's plates and a shaded courtyard away from traffic."
        ),
    ),
    Restaurant(
        name="Tramline Terraces",
        city="lisbon",
        neighbourhood="Sunburst Quarter",
        price_tier="moderate",
        supported_diets=["vegetarian", "vegan", "non_vegetarian"],
        vegetarian_dishes=[
            "Roasted Courgette and Chickpea Bake",
            "Sweet Potato and Spinach Tart",
        ],
        vegan_dishes=[
            "Roasted Courgette and Chickpea Bake",
        ],
        non_vegetarian_dishes=[
            "Crispy Cod Fritters with Rice",
            "Honey-Glazed Chicken Skewers",
        ],
        kid_friendly_notes=(
            "Colouring sheets on arrival, an early 17:30 sitting, and high chairs available."
        ),
    ),
    Restaurant(
        name="The Brass Spit Grillhouse",
        city="lisbon",
        neighbourhood="Old Quay",
        price_tier="moderate",
        supported_diets=["non_vegetarian"],
        vegetarian_dishes=[],
        vegan_dishes=[],
        non_vegetarian_dishes=[
            "Chargrilled Beef Rib Platter",
            "Smoky Pork Sausage Skewer",
        ],
        kid_friendly_notes=(
            "Children's mini-burger available, but there are no vegetarian or vegan mains."
        ),
    ),
    # --- Rome (3 venues) ---
    Restaurant(
        name="Sunbeam Slice & Bowl",
        city="rome",
        neighbourhood="Fountain Arcade",
        price_tier="budget",
        supported_diets=["vegetarian", "non_vegetarian"],
        vegetarian_dishes=[
            "Wood-Fired Margherita and Courgette Pizza",
            "Creamy Mushroom Polenta Bowl",
        ],
        vegan_dishes=[],
        non_vegetarian_dishes=[
            "Ham and Mozzarella Folded Pizza",
            "Turkey Meatball Tomato Pasta",
        ],
        kid_friendly_notes=(
            "Fast counter service, picnic benches, and fruit sorbet cups for dessert."
        ),
    ),
    Restaurant(
        name="Piazza Pebble Trattoria",
        city="rome",
        neighbourhood="Lantern Square",
        price_tier="moderate",
        supported_diets=["vegetarian", "vegan", "non_vegetarian"],
        vegetarian_dishes=[
            "Handmade Ricotta and Basil Ravioli",
            "Charred Aubergine Tomato Pasta",
        ],
        vegan_dishes=[
            "Charred Aubergine Tomato Pasta",
        ],
        non_vegetarian_dishes=[
            "Slow-Simmered Beef Ragu Rigatoni",
            "Crispy Chicken Milanese Strips",
        ],
        kid_friendly_notes=(
            "Dough-shaping table for children before dinner and flexible plain pasta options."
        ),
    ),
    Restaurant(
        name="Velvet Arch Dining Room",
        city="rome",
        neighbourhood="Cypress Cloister",
        price_tier="upscale",
        supported_diets=["vegetarian", "non_vegetarian"],
        vegetarian_dishes=[
            "Truffle Pea and Herb Risotto",
            "Baked Artichoke and Parmesan Tart",
        ],
        vegan_dishes=[],
        non_vegetarian_dishes=[
            "Herb-Roasted Chicken Breast with New Potatoes",
            "Pan-Seared Sea Bass with Buttered Green Beans",
        ],
        kid_friendly_notes=(
            "Quiet corner booths and smaller children's portions prepared on request."
        ),
    ),
    # --- Edinburgh (2 venues) ---
    Restaurant(
        name="Cobble Corner Pantry",
        city="edinburgh",
        neighbourhood="Harbour Green",
        price_tier="budget",
        supported_diets=["vegetarian", "non_vegetarian"],
        vegetarian_dishes=[
            "Cheddar and Leek Bake with Peas",
            "Spiced Carrot and Lentil Soup with Toast",
        ],
        vegan_dishes=[],
        non_vegetarian_dishes=[
            "Roast Chicken and Gravy Mini Pie",
            "Grilled Sausage with Buttered Mash",
        ],
        kid_friendly_notes=(
            "Pram-friendly entrance, quick children's tea menu, and crayons at every table."
        ),
    ),
    Restaurant(
        name="Thistle & Steam Kitchen",
        city="edinburgh",
        neighbourhood="Clocktower Wynd",
        price_tier="moderate",
        supported_diets=["vegetarian", "vegan", "non_vegetarian"],
        vegetarian_dishes=[
            "Roasted Root Vegetable and Oat Crumble",
            "Wild Mushroom Barley Risotto",
        ],
        vegan_dishes=[
            "Roasted Root Vegetable and Oat Crumble",
        ],
        non_vegetarian_dishes=[
            "Braised Lamb Hotpot with Potatoes",
            "Mini Baked Salmon Fishcakes",
        ],
        kid_friendly_notes=(
            "Cosy booths, family board games on the shelf, and warm oat-milk hot chocolate."
        ),
    ),
)
