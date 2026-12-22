"""100% fictional directory for Family Holiday Concierge (v1 + Stage 2).

All venue names, neighbourhoods, dishes, weather outlooks, and family activities
below are synthetic demo data. Lisbon intentionally includes one meat-only venue
('The Brass Spit Grillhouse') so vegetarian filtering can be verified reliably.
"""

from .schemas import FamilyActivity, Restaurant, SeasonalWeather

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


FICTIONAL_WEATHER: tuple[SeasonalWeather, ...] = (
    # --- Lisbon ---
    SeasonalWeather(
        city="lisbon",
        season="spring",
        avg_high_c=20,
        avg_low_c=12,
        rain_chance="low",
        summary="Mild sunshine with a light harbour breeze and occasional passing clouds.",
        packing_tip="Pack light layers, trainers for hills, and a thin jumper for evenings.",
    ),
    SeasonalWeather(
        city="lisbon",
        season="summer",
        avg_high_c=28,
        avg_low_c=18,
        rain_chance="low",
        summary="Bright, warm skies all day with cooler air drifting in from the coast.",
        packing_tip="Bring sun hats, refillable water bottles, and high-factor sun cream.",
    ),
    SeasonalWeather(
        city="lisbon",
        season="autumn",
        avg_high_c=22,
        avg_low_c=14,
        rain_chance="moderate",
        summary="Pleasantly warm afternoons with brief coastal showers later in the week.",
        packing_tip="Pack breathable tops alongside a foldable waterproof jacket.",
    ),
    SeasonalWeather(
        city="lisbon",
        season="winter",
        avg_high_c=15,
        avg_low_c=9,
        rain_chance="high",
        summary="Cooler Atlantic air with crisp bright spells between rain showers.",
        packing_tip="Bring waterproof coats, sturdy grippy shoes, and a compact umbrella.",
    ),
    # --- Rome ---
    SeasonalWeather(
        city="rome",
        season="spring",
        avg_high_c=21,
        avg_low_c=10,
        rain_chance="low",
        summary="Warm, sunny mornings ideal for strolling with gentle evening breezes.",
        packing_tip="Pack cotton layers, sunglasses, and a light cardigan for dinner.",
    ),
    SeasonalWeather(
        city="rome",
        season="summer",
        avg_high_c=32,
        avg_low_c=20,
        rain_chance="low",
        summary="Hot, dry midday sunshine where shaded indoor breaks help keep energy up.",
        packing_tip="Bring sun hats, cooling mist bottles, and light linen or cotton clothes.",
    ),
    SeasonalWeather(
        city="rome",
        season="autumn",
        avg_high_c=23,
        avg_low_c=12,
        rain_chance="moderate",
        summary="Golden afternoon light with occasional warm autumn downpours.",
        packing_tip="Pack comfy walking shoes and a lightweight rain mac.",
    ),
    SeasonalWeather(
        city="rome",
        season="winter",
        avg_high_c=13,
        avg_low_c=5,
        rain_chance="high",
        summary="Chilly mornings and intermittent rain, warming slightly by lunchtime.",
        packing_tip="Bring warm coats, scarves, and indoor-friendly layers for museums.",
    ),
    # --- Edinburgh ---
    SeasonalWeather(
        city="edinburgh",
        season="spring",
        avg_high_c=13,
        avg_low_c=5,
        rain_chance="moderate",
        summary="Fresh, bright intervals mixed with brisk breezes and passing drizzle.",
        packing_tip="Pack cosy fleeces, waterproof coats, and layers you can add or remove.",
    ),
    SeasonalWeather(
        city="edinburgh",
        season="summer",
        avg_high_c=19,
        avg_low_c=11,
        rain_chance="moderate",
        summary="Long daylight hours, mild temperatures, and the odd refreshing shower.",
        packing_tip="Bring light waterproofs, sunglasses, and a jumper for breezy evenings.",
    ),
    SeasonalWeather(
        city="edinburgh",
        season="autumn",
        avg_high_c=13,
        avg_low_c=6,
        rain_chance="high",
        summary="Crisp autumn air with colourful parks and frequent light rain.",
        packing_tip="Pack hooded rain jackets, warm socks, and waterproof trainers.",
    ),
    SeasonalWeather(
        city="edinburgh",
        season="winter",
        avg_high_c=7,
        avg_low_c=1,
        rain_chance="high",
        summary="Cold, blustery days with short daylight hours that suit cosy indoor stops.",
        packing_tip="Bring insulated coats, woolly hats, gloves, and warm waterproof boots.",
    ),
)


FICTIONAL_ACTIVITIES: tuple[FamilyActivity, ...] = (
    # --- Lisbon ---
    FamilyActivity(
        name="Harbour Kite Promenade",
        city="lisbon",
        neighbourhood="Harbour Steps",
        setting="outdoor",
        ideal_seasons=["spring", "summer", "autumn"],
        recommended_ages="4 to 14",
        description=(
            "A flat waterside walkway with wooden model boats, kite-flying lawns, "
            "and shaded benches for snack stops."
        ),
    ),
    FamilyActivity(
        name="Sunburst Tram Mini-Museum",
        city="lisbon",
        neighbourhood="Sunburst Quarter",
        setting="indoor",
        ideal_seasons=["spring", "summer", "autumn", "winter"],
        recommended_ages="3 to 12",
        description=(
            "Interactive vintage tram bells, miniature hillside tracks, and a "
            "family driver-cabin photo corner."
        ),
    ),
    FamilyActivity(
        name="Tile-Painting Puzzle Studio",
        city="lisbon",
        neighbourhood="Old Quay",
        setting="indoor",
        ideal_seasons=["spring", "summer", "autumn", "winter"],
        recommended_ages="5 to 15",
        description=(
            "Hands-on geometric tile painting using washable paints and take-home "
            "coaster magnets."
        ),
    ),
    # --- Rome ---
    FamilyActivity(
        name="Lantern Piazza Puppet Courtyard",
        city="rome",
        neighbourhood="Lantern Square",
        setting="outdoor",
        ideal_seasons=["spring", "summer", "autumn"],
        recommended_ages="3 to 11",
        description=(
            "Short, lively outdoor puppet shows with wooden benches and shaded "
            "archways for families."
        ),
    ),
    FamilyActivity(
        name="Mosaic Makers Children's Workshop",
        city="rome",
        neighbourhood="Fountain Arcade",
        setting="indoor",
        ideal_seasons=["spring", "summer", "autumn", "winter"],
        recommended_ages="5 to 14",
        description=(
            "Air-conditioned craft studio where adults and children build colourful "
            "animal mosaics together."
        ),
    ),
    FamilyActivity(
        name="Cypress Garden Treasure Trail",
        city="rome",
        neighbourhood="Cypress Cloister",
        setting="mixed",
        ideal_seasons=["spring", "summer", "autumn", "winter"],
        recommended_ages="5 to 13",
        description=(
            "A gentle self-guided riddle trail winding between covered cloisters "
            "and shady fountain gardens."
        ),
    ),
    # --- Edinburgh ---
    FamilyActivity(
        name="Harbour Green Kite & Steam Park",
        city="edinburgh",
        neighbourhood="Harbour Green",
        setting="outdoor",
        ideal_seasons=["spring", "summer", "autumn"],
        recommended_ages="4 to 13",
        description=(
            "A breezy park with a miniature whistle-blowing steam railway and an "
            "accessible wooden climbing fort."
        ),
    ),
    FamilyActivity(
        name="Clocktower Storytellers' Hall",
        city="edinburgh",
        neighbourhood="Clocktower Wynd",
        setting="indoor",
        ideal_seasons=["spring", "summer", "autumn", "winter"],
        recommended_ages="4 to 12",
        description=(
            "Cosy interactive folktale sessions with shadow puppets and dress-up "
            "cloaks out of the rain."
        ),
    ),
    FamilyActivity(
        name="Thistle Inventors' Science Loft",
        city="edinburgh",
        neighbourhood="Clocktower Wynd",
        setting="indoor",
        ideal_seasons=["spring", "summer", "autumn", "winter"],
        recommended_ages="6 to 15",
        description=(
            "Hands-on bridge-building tables, optical illusions, and weather "
            "experiments for curious kids."
        ),
    ),
)
