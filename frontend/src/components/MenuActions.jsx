import { useId, useState } from "react";
import { useRatings, useRatingSummary } from "../ratings.js";
import { MEAL_SLOTS, today, useMealPlanContext } from "../mealPlan.js";
import { Icon } from "./Brand.jsx";

// "4.5 ★ (3)" once people have rated an item; nothing before that, so empty states don't clutter cards.
export function RatingSummary({ item }) {
  const rating = useRatingSummary(item);
  if (!rating.rating_count) return null;
  return <span className="menu-rating" aria-label={`${Number(rating.rating_average).toFixed(1)} out of 5 from ${rating.rating_count} community ${rating.rating_count === 1 ? "rating" : "ratings"}`}>
    {Number(rating.rating_average).toFixed(1)} ★ ({rating.rating_count})
  </span>;
}

function RatingPanel({ item }) {
  const context = useRatings();
  const rating = useRatingSummary(item);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  return <div className="menu-panel">
    <p>Is this a healthy choice? 1 (low) to 5 (high). One rating per browser; you can change it.</p>
    <div className="rating-buttons" role="group" aria-label={`Rate ${item.food_item} as a healthy choice`}>{[1, 2, 3, 4, 5].map(score =>
      <button type="button" key={score} aria-pressed={rating.ownScore === score} aria-label={`${score} ${score === 1 ? "star" : "stars"}`} disabled={busy}
        onClick={async () => { setBusy(true); setError(""); try { await context.vote(item.item_id, score); } catch { setError("Rating could not be saved. Try again later."); } finally { setBusy(false); } }}>{score} ★</button>)}
    </div>
    {rating.rating_count > 0 && <p>{Number(rating.rating_average).toFixed(1)}/5 · {rating.rating_count} community {rating.rating_count === 1 ? "rating" : "ratings"}</p>}
    {error && <p role="alert">{error}</p>}
  </div>;
}

function PlanPanel({ item }) {
  const plan = useMealPlanContext();
  const [day, setDay] = useState(today);
  const [slot, setSlot] = useState("lunch");
  const [saved, setSaved] = useState(false);
  return <div className="menu-panel">
    <form className="menu-plan-form" onSubmit={event => { event.preventDefault(); setSaved(plan.add(item, day, slot)); }}>
      <label>Date<input aria-label={`Plan date for ${item.food_item}`} type="date" required value={day} onInput={event => { setDay(event.currentTarget.value); setSaved(false); }} onChange={event => { setDay(event.target.value); setSaved(false); }} /></label>
      <label>Meal<select aria-label={`Meal slot for ${item.food_item}`} value={slot} onChange={event => { setSlot(event.target.value); setSaved(false); }}>{Object.entries(MEAL_SLOTS).map(([key, label]) => <option value={key} key={key}>{label}</option>)}</select></label>
      <button type="submit" className="button-secondary">Save meal</button>
    </form>
    {saved && <p role="status">Saved for {MEAL_SLOTS[slot].toLowerCase()}. <a href="#/plan">View meal plan</a></p>}
  </div>;
}

// One compact row of actions per menu item. Each opens its own panel below the row, one at a time.
export default function MenuActions({ item, children }) {
  const plan = useMealPlanContext();
  const ratings = useRatings();
  const [open, setOpen] = useState(null);
  const id = useId();
  const panel = `${id}-panel`;
  const toggle = name => setOpen(current => (current === name ? null : name));
  if (!plan && !ratings && !children) return null;
  return <div className="menu-actions">
    <div className="menu-action-row">
      {plan && <button type="button" className="menu-action" aria-expanded={open === "plan"} aria-controls={panel}
        aria-label={`Add ${item.food_item} to meal plan`} onClick={() => toggle("plan")}><Icon name="calendar" size={15} />Add to plan</button>}
      {ratings && <button type="button" className="menu-action" aria-expanded={open === "rate"} aria-controls={panel}
        aria-label={`Rate ${item.food_item}`} onClick={() => toggle("rate")}>★ Rate</button>}
      {children}
    </div>
    <div id={panel}>
      {open === "plan" && plan && <PlanPanel item={item} />}
      {open === "rate" && ratings && <RatingPanel item={item} />}
    </div>
  </div>;
}
