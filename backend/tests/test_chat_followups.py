"""Follow-ups reuse the previous request, and replies without menu items are worded by Gemini."""
import pytest

from app.schemas import ChatContext
from app.services.generator import CONVERSE_SYSTEM_PROMPT, GroundedGenerator
from app.services.google_places import GooglePlacesDiscovery
from app.services.overpass_client import BranchDiscoveryService, DiscoveryResult
from tests.conftest import UPM_LAT, UPM_LNG, add_branch
from tests.test_chat_ranking import _menu


async def ask(service, session, message, previous=None):
    context = ChatContext.model_validate(previous.context.model_dump()) if previous is not None else None
    return await service.chat(session, message=message, lat=UPM_LAT, lng=UPM_LNG, previous_context=context)


@pytest.mark.db
async def test_how_about_another_restaurant_keeps_the_ranking_and_drops_the_old_name(db_session):
    service = await _menu(db_session)
    first = await ask(service, db_session, "what is the lowest calorie food in kfc")
    assert first.menu_matches[0].food_item == "Coleslaw"
    moved = await ask(service, db_session, "how about in jollibee?", first)
    assert moved.inspector.constraints.target_brand == "jollibee"
    assert moved.inspector.constraints.sort_by == "calories" and "kfc" not in moved.inspector.constraints.semantic_query
    assert [i.food_item for i in moved.menu_matches][:1] == ["Peach Mango Pie"]
    # A bare restaurant name after a question is the same kind of follow-up.
    bare = await ask(service, db_session, "mcdonalds?", moved)
    assert bare.menu_matches[0].food_item == "McChicken" and bare.context.near is False


@pytest.mark.db
async def test_words_that_matched_nothing_are_not_carried_into_the_next_question(db_session):
    service = await _menu(db_session)
    first = await ask(service, db_session, "lowest calorie food at kfc")
    unknown = await ask(service, db_session, "how about uncle johns", first)
    assert not unknown.menu_matches
    back = await ask(service, db_session, "how about jollibee?", unknown)
    assert "uncle" not in back.inspector.constraints.semantic_query
    assert back.menu_matches and back.menu_matches[0].food_item == "Peach Mango Pie"


@pytest.mark.db
async def test_a_new_dish_in_a_follow_up_stays_at_the_previous_restaurant(db_session):
    service = await _menu(db_session)
    first = await ask(service, db_session, "highest protein at kfc")
    chicken = await ask(service, db_session, "how about chicken", first)
    assert {i.brand_name for i in chicken.menu_matches} == {"KFC"}
    assert chicken.menu_matches[0].food_item == "Zinger Chicken Sandwich"
    fresh = await ask(service, db_session, "spaghetti", chicken)  # not a follow-up: a new search
    assert fresh.inspector.constraints.target_brand is None and fresh.ranking is None


class _ChattyLLM:
    def __init__(self, reply):
        self.reply, self.prompts = reply, []

    async def generate_text(self, system, prompt):
        self.prompts.append((system, prompt))
        return self.reply

    async def generate_json(self, system, prompt, schema):
        return {"recommended_item_id": None}


@pytest.mark.db
async def test_no_match_replies_are_conversational_and_still_checked(db_session):
    service = await _menu(db_session)
    llm = _ChattyLLM("Yes, my replies are written by Google's Gemini model using CalCipher's menu data. "
                     "Nothing on the menus is called gemini, so try a dish like chicken or a place like KFC.")
    service.generator = GroundedGenerator(llm)
    reply = await ask(service, db_session, "is this gemini?")
    assert reply.answer.startswith("Yes, my replies are written by Google's Gemini")
    assert reply.inspector.generator_used == "llm"
    system, prompt = llm.prompts[0]
    assert system == CONVERSE_SYSTEM_PROMPT
    assert "No restaurant or menu item anywhere in the catalog matches “gemini”" in prompt
    assert "Covered restaurants: Jollibee, KFC, Mang Inasal, McDonald's." in prompt

    # A number the facts don't support sends the reply back to the template.
    service.generator = GroundedGenerator(_ChattyLLM("Nothing matched, but KFC has 12 chicken items."))
    checked = await ask(service, db_session, "is this gemini?")
    assert checked.answer.startswith("No menu items matching") and checked.inspector.generator_used == "template"


@pytest.mark.db
async def test_unasked_price_sentences_are_left_out(db_session):
    service = await _menu(db_session)
    llm = _ChattyLLM("The McChicken from McDonald's has 400 calories. Prices are coming soon for these items.")
    service.generator = GroundedGenerator(llm)
    reply = await ask(service, db_session, "chicken under 500 kcal")
    assert reply.answer.startswith("The McChicken from McDonald's has 400 calories.") and "Prices" not in reply.answer
    budget = await ask(service, db_session, "cheap chicken under 500 kcal")
    assert "Prices are coming soon" in budget.answer


@pytest.mark.db
async def test_dish_missing_at_one_restaurant_mentions_matches_elsewhere(db_session):
    service = await _menu(db_session)
    llm = _ChattyLLM("Mang Inasal doesn't list spaghetti, but Jollibee does.")
    service.generator = GroundedGenerator(llm)
    reply = await ask(service, db_session, "spaghetti at mang inasal")
    assert reply.answer == "Mang Inasal doesn't list spaghetti, but Jollibee does."
    assert "Without the restaurant and limits, 1 menu item at covered restaurants match “spaghetti”" in llm.prompts[0][1]


async def _near_world(session):
    service = await _menu(session)
    service.discovery.ensure_branches = BranchDiscoveryService(None, None, enabled=False).ensure_branches
    await add_branch(session, osm_id=771001, poi_name="KFC Taft", lat=UPM_LAT + 0.002, lng=UPM_LNG, slug="kfc")
    await add_branch(session, osm_id=771002, poi_name="KFC Vito Cruz", lat=UPM_LAT + 0.01, lng=UPM_LNG, slug="kfc")
    return service


@pytest.mark.db
async def test_is_a_restaurant_near_me_names_the_nearest_branch(db_session):
    service = await _near_world(db_session)
    reply = await ask(service, db_session, "is kfc near me")
    assert reply.answer.startswith("Yes. The nearest KFC is KFC Taft, about 0.22 km from your pin.")
    assert "2 KFC branches within 3 km" in reply.answer and reply.context.near
    nearest = await ask(service, db_session, "where is the nearest jollibee")  # no Jollibee on the map
    assert nearest.answer.startswith("I couldn't find a Jollibee within 10 km of your pin.")


@pytest.mark.db
async def test_place_answer_is_worded_by_gemini_from_the_branch_facts(db_session):
    service = await _near_world(db_session)
    llm = _ChattyLLM("Yes, KFC Taft is just 0.22 km from your pin, and KFC Vito Cruz is 1.11 km away.")
    service.generator = GroundedGenerator(llm)
    reply = await ask(service, db_session, "is kfc near me")
    assert reply.answer.startswith("Yes, KFC Taft is just 0.22 km") and reply.inspector.generator_used == "llm"
    assert "KFC Taft, 0.22 km away; KFC Vito Cruz, 1.11 km away" in llm.prompts[0][1]


class _NearbyWriter(_ChattyLLM):
    async def generate_text(self, system, prompt):
        self.prompts.append((system, prompt))
        assert "<retrieved_records>" in prompt and "KFC Taft" in prompt
        return self.reply


@pytest.mark.db
async def test_nearby_pending_matches_are_written_by_gemini(db_session):
    service = await _near_world(db_session)
    llm = _NearbyWriter("The Zinger Chicken Sandwich at KFC Taft, 0.22 km away, has 32 g of protein and 520 calories.")
    service.generator = GroundedGenerator(llm)
    reply = await ask(service, db_session, "give me a high protein food item near me")
    assert reply.answer.startswith("The Zinger Chicken Sandwich at KFC Taft, 0.22 km away")
    assert reply.answer.endswith("Source values are pending review.") and reply.inspector.generator_used == "llm"
    assert "ranked by protein, highest first" in llm.prompts[0][1]


@pytest.mark.db
async def test_spelled_out_numbers_send_a_place_answer_back_to_the_template(db_session):
    service = await _near_world(db_session)
    service.generator = GroundedGenerator(_ChattyLLM("Yes, there are two KFC branches within three km of your pin."))
    reply = await ask(service, db_session, "is kfc near me")
    assert reply.answer.startswith("Yes. The nearest KFC is KFC Taft") and reply.inspector.generator_used == "template"


def _place(place_id, name, slug, dlat):
    return {"place_id": place_id, "attributions": [], "osm_type": None, "osm_id": None, "poi_name": name,
            "matched_brand_slug": slug, "amenity_type": "fast_food_restaurant", "latitude": UPM_LAT + dlat,
            "longitude": UPM_LNG, "address_hint": f"{name}, Manila"}


class _FakeGoogle(GooglePlacesDiscovery):
    """Google's nearby list holds only the given places; brand searches find that brand's branches."""

    def __init__(self, nearby, branches):
        self.nearby, self.branches, self.calls = nearby, branches, []

    async def ensure_branches(self, session, lat, lng, radius_km, *, brand=None, **_):
        self.calls.append(brand)
        places = self.branches.get(brand, []) if brand else self.nearby
        return DiscoveryResult("live", False, round(radius_km * 1000), len(places), places=list(places))


@pytest.mark.db
async def test_general_near_me_search_also_looks_up_covered_restaurants_by_name(db_session):
    service = await _menu(db_session)
    service.discovery = _FakeGoogle(
        nearby=[_place("p1", "Kanto Grill", None, 0.001), _place("p2", "Mang Inasal Taft", "mang inasal", 0.004)],
        branches={"kfc": [_place("k1", "KFC Taft", "kfc", 0.002), _place("x", "Kanto Grill", None, 0.001)]})
    reply = await ask(service, db_session, "give me a high protein food item near me")
    # Mang Inasal was already in Google's nearby list, so only the other matching brands are looked up.
    assert service.discovery.calls[0] is None and "mang inasal" not in service.discovery.calls[1:]
    assert set(service.discovery.calls[1:]) == {"jollibee", "kfc", "mcdonalds"}
    names = [(i.food_item, i.poi_name) for i in reply.catalog_matches]
    assert names[0] == ("Chicken Inasal Pecho", "Mang Inasal Taft")
    assert ("Zinger Chicken Sandwich", "KFC Taft") in names
    assert reply.inspector.discovery[0].matched_count == 2


@pytest.mark.db
async def test_a_named_restaurant_near_me_needs_no_extra_lookups(db_session):
    service = await _menu(db_session)
    service.discovery = _FakeGoogle(nearby=[], branches={"kfc": [_place("k1", "KFC Taft", "kfc", 0.002)]})
    reply = await ask(service, db_session, "kfc chicken near me")
    assert service.discovery.calls == ["kfc"]
    assert {i.poi_name for i in reply.catalog_matches} == {"KFC Taft"}
