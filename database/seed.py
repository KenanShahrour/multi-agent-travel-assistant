import asyncio
from sqlalchemy import select

from database.db import engine, AsyncSessionLocal
from database.models import (
    Base,
    Activity,
    ActivityVariation,
    ActivityImage,
    ActivityPolicy,
)


async def create_tables():
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


def _default_policies() -> list[ActivityPolicy]:
    return [
        ActivityPolicy(
            policy_type="CANCELLATION",
            policy_text="Free cancellation up to 24 hours before start time. No-shows are non-refundable.",
            is_active=True,
        ),
        ActivityPolicy(
            policy_type="RESCHEDULE",
            policy_text="Reschedule allowed up to 12 hours before start time, subject to availability.",
            is_active=True,
        ),
    ]


def _mk_activity(
    slug: str,
    name: str,
    description: str,
    city: str,
    category: str,
    images: list[str],
    variations: list[ActivityVariation],
) -> Activity:
    a = Activity(
        slug=slug,
        name=name,
        description=description,
        city=city,
        category=category,
        is_active=True,
    )

    a.variations = variations
    a.images = [
        ActivityImage(url=url, alt_text=f"{name} image {i+1}", sort_order=i)
        for i, url in enumerate(images)
    ]
    a.policies = _default_policies()
    return a


async def seed_data():
    async with AsyncSessionLocal() as session:
        # Prevent reseeding if already present
        existing = await session.execute(select(Activity).limit(1))
        if existing.scalar_one_or_none():
            return

        activities: list[Activity] = []

        activities.append(
            _mk_activity(
                slug="dubai-desert-safari",
                name="Dubai Desert Safari",
                description="Dune bashing, sunset views, BBQ dinner, and live entertainment in the desert.",
                city="Dubai",
                category="Outdoor",
                images=[
                    "https://saharadesertdubai.com/storage/tours/images/zaZMzdB3X3AuvUKjX66iMDIB6igNc8Y2PN0dYIEn.jpg",
                    "https://cdn.twocontinents.com/cdn-cgi/image/width=3840/https://cdn.twocontinents.com/pustynne_safari_w_dubaju_dcdd154edc.webp",
                ],
                variations=[
                    ActivityVariation(label="Standard (shared) - 18:00", start_time="18:00", capacity=20, price_aed=250, is_available=True),
                    ActivityVariation(label="Private 4x4 - 18:00", start_time="18:00", capacity=4, price_aed=900, is_available=True),
                    ActivityVariation(label="Sunrise Safari - 06:00", start_time="06:00", capacity=10, price_aed=300, is_available=False),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="burj-khalifa-at-the-top",
                name="Burj Khalifa At The Top",
                description="Visit the observation decks with panoramic views over Dubai.",
                city="Dubai",
                category="Attraction",
                images=[
                    "https://www.guardianglass.com/content/guardianindustriesholdings/me-africa/me/en/projects/project-details/the-burj-khalifa/_jcr_content/root/responsivegrid/project_hero/image.coreimg.jpeg/1745311932814/project3-silver20-ame-dubai-burj-khalifa-mixeduse-facility.jpeg",
                    "https://encrypted-tbn0.gstatic.com/images?q=tbn:ANd9GcRAISdDXOfSkxMMxiFXH0z2fDcjWmYvrq2oZw&s",
                ],
                variations=[
                    ActivityVariation(label="Non-prime time - 10:00", start_time="10:00", capacity=30, price_aed=180, is_available=True),
                    ActivityVariation(label="Prime time - 19:00", start_time="19:00", capacity=0, price_aed=260, is_available=False),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="dubai-marina-dhow-cruise",
                name="Dubai Marina Dhow Cruise",
                description="Evening dhow cruise through Dubai Marina with dinner and skyline views.",
                city="Dubai",
                category="Cruise",
                images=["https://www.bigbustours.com/media/catalog/product/t/o/tour-dubai-marina-dinner-cruise-hero-v2.jpg"],
                variations=[
                    ActivityVariation(label="Dinner cruise - 20:00", start_time="20:00", capacity=40, price_aed=180, is_available=True),
                    ActivityVariation(label="VIP seating - 20:00", start_time="20:00", capacity=10, price_aed=320, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="museum-of-the-future",
                name="Museum of the Future",
                description="Explore immersive exhibits on technology, innovation, and future possibilities.",
                city="Dubai",
                category="Museum",
                images=["https://37a0829c.delivery.rocketcdn.me/wp-content/uploads/2025/06/museum-of-the-future-tickets-price-1024x682.webp"],
                variations=[
                    ActivityVariation(label="Morning entry - 11:00", start_time="11:00", capacity=25, price_aed=145, is_available=True),
                    ActivityVariation(label="Afternoon entry - 15:00", start_time="15:00", capacity=25, price_aed=145, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="global-village",
                name="Global Village",
                description="Seasonal cultural festival park with pavilions, food, shopping, and shows.",
                city="Dubai",
                category="Entertainment",
                images=["https://media-cdn.tripadvisor.com/media/attractions-splice-spp-674x446/0f/8c/99/e2.jpg"],
                variations=[
                    ActivityVariation(label="General entry - 17:00", start_time="17:00", capacity=200, price_aed=30, is_available=True),
                    ActivityVariation(label="General entry - 19:00", start_time="19:00", capacity=200, price_aed=30, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="atlantis-aquaventure",
                name="Aquaventure Waterpark (Atlantis)",
                description="Full-day waterpark access with slides, lazy river, and beach entry.",
                city="Dubai",
                category="Waterpark",
                images=["https://dynamic-media-cdn.tripadvisor.com/media/photo-o/29/6a/5d/71/caption.jpg?w=1200&h=-1&s=1"],
                variations=[
                    ActivityVariation(label="Day pass - 10:00", start_time="10:00", capacity=150, price_aed=299, is_available=True),
                    ActivityVariation(label="Day pass + locker - 10:00", start_time="10:00", capacity=80, price_aed=349, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="dubai-frame",
                name="Dubai Frame",
                description="Iconic landmark with views of old and new Dubai from a sky bridge.",
                city="Dubai",
                category="Attraction",
                images=["https://www.dubai.it/en/wp-content/uploads/sites/142/dubai-frame-tickets-hd.jpg"],
                variations=[
                    ActivityVariation(label="Entry - 12:00", start_time="12:00", capacity=60, price_aed=50, is_available=True),
                    ActivityVariation(label="Entry - 16:00", start_time="16:00", capacity=60, price_aed=50, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="miracle-garden",
                name="Dubai Miracle Garden",
                description="Walk through seasonal flower displays and themed installations.",
                city="Dubai",
                category="Outdoor",
                images=["https://gmz.ae/wp-content/uploads/2025/02/Miracle-Garden-Dubai-1200x900.png"],
                variations=[
                    ActivityVariation(label="Entry - 10:00", start_time="10:00", capacity=120, price_aed=75, is_available=True),
                    ActivityVariation(label="Entry - 14:00", start_time="14:00", capacity=120, price_aed=75, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="ski-dubai",
                name="Ski Dubai",
                description="Indoor ski park access with snow activities and chairlift rides.",
                city="Dubai",
                category="Adventure",
                images=["https://dynamic-media-cdn.tripadvisor.com/media/photo-o/2b/96/fe/14/caption.jpg?w=1200&h=-1&s=1"],
                variations=[
                    ActivityVariation(label="Snow park - 11:00", start_time="11:00", capacity=80, price_aed=220, is_available=True),
                    ActivityVariation(label="Slope session - 13:00", start_time="13:00", capacity=40, price_aed=280, is_available=True),
                ],
            )
        )

        activities.append(
            _mk_activity(
                slug="ain-dubai",
                name="Ain Dubai (Observation Wheel)",
                description="Observation wheel experience with city and sea views from Bluewaters Island.",
                city="Dubai",
                category="Attraction",
                images=["https://cdn-imgix.headout.com/media/images/325912c6-6c71-4775-8f97-e5d6bcdea225-1762851396514-326136.jpg?auto=format&w=900&h=562.5&q=90&ar=16%3A10&crop=faces%2Ccenter&fit=crop"],
                variations=[
                    ActivityVariation(label="Standard cabin - 18:00", start_time="18:00", capacity=60, price_aed=130, is_available=True),
                    ActivityVariation(label="Sunset cabin - 19:00", start_time="19:00", capacity=60, price_aed=160, is_available=True),
                ],
            )
        )

        session.add_all(activities)
        await session.commit()


async def main():
    await create_tables()
    await seed_data()
    print("✅ SQLite ready: app.db created and seeded.")


if __name__ == "__main__":
    asyncio.run(main())