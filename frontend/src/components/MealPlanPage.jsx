import { formatCalories } from "../macros.js";
import { useState } from "react";
import { MEAL_SLOTS, calorieTotals, nutritionTotals, today, weekDays, shiftDay, useMealPlanContext } from "../mealPlan.js";
import { Icon } from "./Brand.jsx";
const dateLabel = (day, options) => new Intl.DateTimeFormat("en-PH", { timeZone: "UTC", ...options }).format(new Date(`${day}T12:00:00Z`));

export default function MealPlanPage({ headingRef }) {
  const plan = useMealPlanContext();
  const [day, setDay] = useState(today);
  const [view, setView] = useState("day");
  const entries = plan.entries.filter(entry => entry.day === day);
  const totals = calorieTotals(entries);
  const total = totals.calories;
  const totalLabel = formatCalories(totals);
  const goal = plan.targets?.[day];
  return <section className="meal-plan-page">
    <div className="page-title-row"><div><h1 ref={headingRef} tabIndex={-1}>Meal plan</h1><p className="page-lead">Plan a meal, a day or the week ahead.</p></div><label className="plan-day">Plan date<input aria-label="Meal plan date" type="date" value={day} onInput={event => { if (event.currentTarget.value) setDay(event.currentTarget.value); }} onChange={event => { if (event.target.value) setDay(event.target.value); }} /></label></div>
    <div className="plan-view-switch" role="group" aria-label="Meal plan view"><button type="button" aria-pressed={view === "day"} onClick={() => setView("day")}>Day</button><button type="button" aria-pressed={view === "week"} onClick={() => setView("week")}>Week</button><button type="button" disabled aria-label="Month view, coming soon">Month <small>Soon</small></button></div>
    {plan.storageUnavailable && <p role="status">Your browser cannot save this plan between visits.</p>}
    {view === "week" && <section className="week-calendar" aria-label="Weekly meal plan"><header><button className="icon-button" aria-label="Previous week" onClick={() => setDay(shiftDay(day,-7))}><Icon name="arrow" size={18} /></button><h2>Week of {dateLabel(weekDays(day)[0],{month:"short",day:"numeric"})}</h2><button className="icon-button" aria-label="Next week" onClick={() => setDay(shiftDay(day,7))}><Icon name="arrow" size={18} /></button></header><div className="week-days">{weekDays(day).map(date => {
      const meals = plan.entries.filter(entry => entry.day === date); const calories = formatCalories(calorieTotals(meals));
      return <button type="button" key={date} aria-pressed={date === day} aria-label={`${dateLabel(date,{weekday:"long",month:"short",day:"numeric"})}: ${meals.length} meals`} onClick={() => setDay(date)}><span>{dateLabel(date,{weekday:"short"}).slice(0,2)}</span><strong>{dateLabel(date,{day:"numeric"})}</strong><small>{calories} kcal</small></button>;
    })}</div></section>}
    <section className="daily-progress" aria-label="Daily calorie plan"><div><h2>{dateLabel(day,{weekday:"long",month:"short",day:"numeric"})}</h2><p><strong className="num">{totalLabel} kcal</strong>{goal ? ` of ${goal} kcal planned` : " planned"}</p></div><label className="field target-field">Daily calorie target<input type="number" min="1" max="10000" step="1" placeholder="Set your target" value={goal ?? ""} onChange={event => plan.setTarget(day,event.target.value)} /></label><progress aria-label="Daily calorie progress" aria-valuetext={goal ? `${totalLabel} of ${goal} kcal planned` : "Set a calorie target to see progress"} max={goal || 1} value={goal ? Math.min(total,goal) : 0} /><p className="progress-note">{goal ? totals.calories_min !== total ? "Progress uses the upper end of the calorie range." : total > goal ? `${Number((total-goal).toFixed(6))} kcal above your target` : `${Number((goal-total).toFixed(6))} kcal left in your plan` : "Enter your own daily target to track your plan."}</p></section>
    <dl className="plan-totals">{[["Protein","protein_g"],["Carbs","carbs_g"],["Fat","fat_g"]].map(([label,field]) => { const sum = nutritionTotals(entries,field); if (entries.length && sum.missing === entries.length) return null; return <div key={field}><dt>{label}</dt><dd>{`${Number(sum.known.toFixed(2))} g`}</dd>{sum.missing > 0 && <small>{sum.missing} {sum.missing === 1 ? "meal is" : "meals are"} missing {label.toLowerCase()}</small>}</div>; })}</dl>
    <div className="plan-slots">{Object.entries(MEAL_SLOTS).map(([key,label]) => <section className="plan-slot" key={key}><h2>{label}</h2>{entries.filter(entry=>entry.slot===key).map(entry => <article className="planned-meal" key={entry.id}><div className="planned-meal-heading"><div><p>{entry.item.brand_name}</p><h3>{entry.item.food_item}</h3></div><button className="icon-button" type="button" aria-label={`Remove ${entry.item.food_item} from meal plan`} onClick={()=>plan.remove(entry.id)}><Icon name="close" size={18} /></button></div><p>{formatCalories(entry.item)} kcal</p><p className="planned-meal-status">{entry.item.is_verified ? "Reviewed source" : "Pending review"} · {entry.item.serving_size || "Serving size unavailable"}</p>{typeof entry.item.menu_note === "string" && entry.item.menu_note && <p className="menu-note">{entry.item.menu_note}</p>}{/^https?:\/\//i.test(entry.item.nutrition_source_url || entry.item.source_post_url || "") && <a href={entry.item.nutrition_source_url || entry.item.source_post_url} target="_blank" rel="noreferrer">Source ↗</a>}</article>)}{!entries.some(entry=>entry.slot===key) && <div className="plan-slot-empty"><p>No {label.toLowerCase()} planned.</p><a href="#/search">Choose a meal<Icon name="arrow" size={15}/></a></div>}</section>)}</div>
  </section>;
}
