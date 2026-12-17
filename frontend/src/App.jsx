import { useMemo, useState } from "react";
import {
  CalendarDays,
  House,
  Layers,
  Users,
  Wallet,
  Clock3,
  Bell,
  MapPin,
  ClipboardCheck,
  Sparkles,
  Send,
  SlidersHorizontal,
  Heart,
  Camera,
  Flower2,
  Car,
  Utensils,
  Menu,
  X,
  ArrowRight,
  Phone,
  Star,
  Bookmark,
  ChevronRight,
  RefreshCw,
  Gift,
} from "lucide-react";
import { PieChart, Pie, Cell, ResponsiveContainer, Tooltip } from "recharts";
import "./App.css";

const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://localhost:8000";

const categories = [
  { key: "venue", label: "Venue", icon: MapPin },
  { key: "catering", label: "Catering", icon: Utensils },
  { key: "decoration", label: "Decoration", icon: Heart },
  { key: "photography", label: "Photography", icon: Camera },
  { key: "makeup", label: "Makeup", icon: Flower2 },
  { key: "transport", label: "Transport", icon: Car },
];

const navigation = [
  { label: "Overview", icon: House },
  { label: "Budget Planner", icon: Layers },
  { label: "Vendors", icon: Users },
  { label: "Venue Map", icon: MapPin },
  { label: "Checklist", icon: ClipboardCheck },
  { label: "AI Assistant", icon: Sparkles },
];

const examples = [
  { label: "Wedding", icon: CalendarDays },
  { label: "Engagement", icon: Heart },
  { label: "Birthday", icon: Gift },
  { label: "Corporate Event", icon: Layers },
];

const chartColors = [
  "#9A4CE0",
  "#F2B65D",
  "#E985B0",
  "#56C98B",
  "#B87AE8",
  "#F28B78",
];

function readValue(object, keys, fallback = "") {
  if (!object || typeof object !== "object") return fallback;
  for (const key of keys) {
    const value = object[key];
    if (value !== undefined && value !== null && value !== "") return value;
  }
  return fallback;
}

function money(value) {
  const number = Number(value);
  if (!Number.isFinite(number)) return "—";
  return new Intl.NumberFormat("en-IN", {
    style: "currency",
    currency: "INR",
    maximumFractionDigits: 0,
  }).format(number);
}

function getVendorName(vendor) {
  return readValue(
    vendor,
    ["name", "business_name", "vendor_name", "title"],
    "Vendor",
  );
}

function getVendorPrice(vendor) {
  return readValue(
    vendor,
    ["price", "starting_price", "estimated_price", "cost"],
    null,
  );
}

function Header({ onMenu }) {
  return (
    <header className="topbar">
      <button
        className="mobile-menu icon-button"
        onClick={onMenu}
        aria-label="Open menu"
      >
        <Menu size={22} />
      </button>
      <a className="brand" href="#home">
        <span className="brand-mark">
          <CalendarDays size={29} />
        </span>
        <span>
          <strong>
            EventPilot <b>AI</b>
          </strong>
          <small>Your Intelligent Event Planning Assistant</small>
        </span>
      </a>
      <nav className="top-links">
        <a className="top-link active" href="#home">
          <House size={18} />
          Home
        </a>
        <a className="top-link" href="#plan">
          <CalendarDays size={18} />
          Plan Event
        </a>
        <a className="top-link" href="#vendors">
          <Layers size={18} />
          Vendors
        </a>
        <a className="top-link" href="#budget">
          <Wallet size={18} />
          Budget
        </a>
        <a className="top-link" href="#timeline">
          <Clock3 size={18} />
          Timeline
        </a>
      </nav>
      <div className="top-actions">
        <button className="icon-button notification" aria-label="Notifications">
          <Bell size={21} />
          <i />
        </button>
        <button className="avatar" aria-label="Profile">
          NK
        </button>
      </div>
    </header>
  );
}

function Sidebar({ active, setActive, open, onClose }) {
  return (
    <>
      {open && (
        <button
          className="sidebar-scrim"
          onClick={onClose}
          aria-label="Close menu"
        />
      )}
      <aside className={`sidebar ${open ? "sidebar-open" : ""}`}>
        <div className="sidebar-mobile-head">
          <strong>Menu</strong>
          <button
            className="icon-button"
            onClick={onClose}
            aria-label="Close menu"
          >
            <X />
          </button>
        </div>
        {navigation.map(({ label, icon: Icon }) => (
          <button
            key={label}
            className={`side-link ${active === label ? "selected" : ""}`}
            onClick={() => {
              setActive(label);
              onClose();
            }}
          >
            <Icon size={21} strokeWidth={1.9} />
            <span>{label}</span>
          </button>
        ))}
        <div className="sidebar-floral" aria-hidden="true">
          <span>✿</span>
          <span>❀</span>
          <span>✧</span>
        </div>
      </aside>
    </>
  );
}

function Hero({ prompt, setPrompt, onSubmit, loading }) {
  return (
    <section className="hero" id="plan">
      <div className="hero-content">
        <span className="eyebrow">
          <Sparkles size={13} /> AI-POWERED EVENT PLANNING
        </span>
        <h1>
          Plan Your <span>Perfect Event</span>
        </h1>
        <p>Find venues, vendors, manage budget and more — all with AI</p>
        <form className="prompt-box" onSubmit={onSubmit}>
          <Sparkles className="prompt-sparkle" size={21} />
          <input
            value={prompt}
            onChange={(event) => setPrompt(event.target.value)}
            placeholder="Describe your event, location, guests and budget..."
            aria-label="Describe your event"
            minLength={5}
            required
          />
          <button type="submit" disabled={loading} aria-label="Plan my event">
            {loading ? (
              <RefreshCw className="spin" size={20} />
            ) : (
              <Send size={20} />
            )}
          </button>
        </form>
        <div className="examples">
          <span>Try examples:</span>
          {examples.map(({ label, icon: Icon }) => (
            <button
              key={label}
              onClick={() => setPrompt(`Plan a ${label.toLowerCase()} event`)}
              type="button"
            >
              <Icon size={15} />
              {label}
            </button>
          ))}
        </div>
      </div>
    </section>
  );
}

function SummaryCards({ event, budget }) {
  const eventType = readValue(
    event,
    ["event_type", "event", "type"],
    "Not set",
  );
  const location = readValue(event, ["location", "city"], "Not set");
  const guests = readValue(
    event,
    ["guest_count", "guests", "number_of_guests"],
    "—",
  );
  return (
    <section className="summary-grid" aria-label="Event summary">
      <SummaryCard
        icon={<CalendarDays />}
        label="Event"
        value={String(eventType)}
        tone="gold"
      />
      <SummaryCard
        icon={<MapPin />}
        label="Location"
        value={String(location)}
        tone="blue"
      />
      <SummaryCard
        icon={<Users />}
        label="Guests"
        value={String(guests)}
        tone="pink"
      />
      <SummaryCard
        icon={<Wallet />}
        label="Total Budget"
        value={budget ? money(budget) : "Not set"}
        tone="coral"
      />
    </section>
  );
}

function SummaryCard({ icon, label, value, tone }) {
  return (
    <article className="summary-card">
      <span className={`summary-icon ${tone}`}>{icon}</span>
      <span className="summary-copy">
        <small>{label}</small>
        <strong>{value}</strong>
      </span>
    </article>
  );
}

function BudgetSection({ budgetPlan }) {
  const [adjustments, setAdjustments] = useState({});
  const [showControls, setShowControls] = useState(false);

  const allocations = useMemo(() => {
    if (!budgetPlan || typeof budgetPlan !== "object") return [];
    const source = readValue(
      budgetPlan,
      ["allocations", "category_allocations", "breakdown", "category_budgets"],
      null,
    );
    if (Array.isArray(source)) {
      return source
        .map((item) => ({
          name: readValue(item, ["category", "name", "service"], "Other"),
          amount: Number(readValue(item, ["amount", "allocated", "budget"], 0)),
        }))
        .filter((item) => item.amount > 0);
    }
    if (source && typeof source === "object") {
      return Object.entries(source)
        .map(([name, value]) => ({
          name,
          amount: Number(
            typeof value === "object"
              ? readValue(value, ["amount", "allocated", "budget"], 0)
              : value,
          ),
        }))
        .filter((item) => item.amount > 0);
    }
    return [];
  }, [budgetPlan]);

  const total = Number(
    readValue(budgetPlan, ["total_budget", "total", "budget"], 0),
  );
  const allocated = Number(
    readValue(
      budgetPlan,
      ["allocated", "total_allocated", "allocated_amount"],
      allocations.reduce((sum, item) => sum + item.amount, 0),
    ),
  );
  const contingency = Number(
    readValue(
      budgetPlan,
      ["contingency", "remaining", "unallocated"],
      Math.max(0, total - allocated),
    ),
  );
  const chartData = allocations.map((item) => ({
    ...item,
    value: item.amount,
  }));

  return (
    <section className="budget-grid" id="budget">
      <article className="panel allocation-panel">
        <div className="panel-heading">
          <h2>Budget Allocation</h2>
          <button
            className="soft-button"
            onClick={() => setShowControls(!showControls)}
          >
            <SlidersHorizontal size={16} /> Manage Budget
          </button>
        </div>
        {chartData.length ? (
          <>
            <div className="allocation-content">
              <div className="donut-wrap">
                <ResponsiveContainer width="100%" height="100%">
                  <PieChart>
                    <Pie
                      data={chartData}
                      dataKey="value"
                      nameKey="name"
                      innerRadius="64%"
                      outerRadius="88%"
                      paddingAngle={2}
                      stroke="none"
                    >
                      {chartData.map((entry, index) => (
                        <Cell
                          key={entry.name}
                          fill={chartColors[index % chartColors.length]}
                        />
                      ))}
                    </Pie>
                    <Tooltip formatter={(value) => money(value)} />
                  </PieChart>
                </ResponsiveContainer>
                <div className="donut-center">
                  <strong>
                    {total > 0
                      ? `${Math.round((allocated / total) * 100)}%`
                      : "—"}
                  </strong>
                  <span>Allocated</span>
                </div>
              </div>
              <div className="allocation-legend">
                {chartData.map((item, index) => (
                  <div className="legend-row" key={item.name}>
                    <i
                      style={{
                        background: chartColors[index % chartColors.length],
                      }}
                    />
                    <span>{item.name}</span>
                    <strong>{money(item.amount)}</strong>
                    <small>
                      {total
                        ? `${((item.amount / total) * 100).toFixed(1)}%`
                        : ""}
                    </small>
                  </div>
                ))}
              </div>
            </div>
            <div className="budget-totals">
              <span>
                Allocated: <strong>{money(allocated)}</strong>
              </span>
              <span>
                Contingency: <strong>{money(contingency)}</strong>
              </span>
            </div>
          </>
        ) : (
          <div className="empty-budget">
            <Wallet size={30} />
            <strong>Your budget plan will appear here</strong>
            <span>
              Describe your event above to generate a budget allocation.
            </span>
          </div>
        )}
        {showControls && (
          <div className="controls-inline">
            <strong>Budget controls</strong>
            <p>
              Allocation adjustments will be enabled when the budget API
              supports saving revised amounts.
            </p>
          </div>
        )}
      </article>

      <article className="panel controls-panel">
        <div className="panel-heading">
          <h2>Budget Controls</h2>
        </div>
        {allocations.length ? (
          <div className="control-list">
            {allocations.slice(0, 5).map((item, index) => (
              <label className="control-item" key={item.name}>
                <span className="control-icon">
                  {
                    [
                      <Camera />,
                      <Flower2 />,
                      <MapPin />,
                      <Utensils />,
                      <Car />,
                    ][index]
                  }
                </span>
                <span className="control-main">
                  <span>
                    <strong>{item.name}</strong>
                    <b>{money(item.amount)}</b>
                  </span>
                  <input
                    type="range"
                    min="0"
                    max="100"
                    defaultValue={Math.round(
                      total ? (item.amount / total) * 100 : 0,
                    )}
                    onChange={(event) =>
                      setAdjustments((current) => ({
                        ...current,
                        [item.name]: event.target.value,
                      }))
                    }
                    aria-label={`${item.name} budget percentage`}
                  />
                </span>
              </label>
            ))}
            <button
              className="outline-button"
              onClick={() => setShowControls(true)}
            >
              <RefreshCw size={17} /> Adjust & Reallocate
            </button>
            {Object.keys(adjustments).length > 0 && (
              <small className="hint">
                Adjustments are a local preview; they are not saved to the
                backend.
              </small>
            )}
          </div>
        ) : (
          <div className="empty-budget compact">
            <SlidersHorizontal size={27} />
            <strong>Budget controls</strong>
            <span>Generate an event plan to see category controls.</span>
          </div>
        )}
      </article>
    </section>
  );
}


function getContactValue(vendor, field) {
  const direct = vendor?.[field];

  if (typeof direct === "string" && direct.trim()) {
    return direct.trim();
  }

  const nested = vendor?.contact_profile?.[field]?.value;

  return typeof nested === "string" ? nested.trim() : "";
}

function getVendorLinks(vendor) {
  const phone = getContactValue(vendor, "phone");
  const website =
    getContactValue(vendor, "website") ||
    vendor?.website ||
    vendor?.source_url ||
    "";

  const digits = phone.replace(/\D/g, "");
  const validPhone =
    digits.length >= 10 && digits.length <= 13;

  const validWebsite =
    typeof website === "string" &&
    /^https?:\/\//i.test(website);

  const latitude = vendor?.latitude;
  const longitude = vendor?.longitude;

  const mapUrl =
    Number.isFinite(Number(latitude)) &&
    Number.isFinite(Number(longitude))
      ? `https://www.google.com/maps/search/?api=1&query=${latitude},${longitude}`
      : `https://www.google.com/maps/search/?api=1&query=${encodeURIComponent(
          `${getVendorName(vendor)} ${vendor?.location || vendor?.address || ""}`
        )}`;

  return {
    phone: validPhone ? `tel:${digits}` : "",
    website: validWebsite ? website : "",
    map: mapUrl,
  };
}

function VendorCard({ vendor, category }) {
  const name = getVendorName(vendor);
  const price = getVendorPrice(vendor);

  const image = readValue(
    vendor,
    ["image_url", "image", "photo_url"],
    ""
  );

  const rating = readValue(
    vendor,
    ["rating", "average_rating"],
    null
  );

  const address = readValue(
    vendor,
    ["address", "location", "area"],
    "Location not provided"
  );

  const links = getVendorLinks(vendor);

  const contactUrl =
    links.phone || links.website || links.map;

  return (
    <article className="vendor-card">
      <div className="vendor-image">
        {image ? (
          <img src={image} alt={name} loading="lazy" />
        ) : (
          <div className="vendor-image-placeholder">
            <CalendarDays size={30} />
            <span>Vendor image unavailable</span>
          </div>
        )}

        <span className="vendor-tag">{category}</span>

        <button
          className="favorite-button"
          aria-label={`Save ${name}`}
          type="button"
        >
          <Heart size={18} />
        </button>
      </div>

      <div className="vendor-info">
        <h3>{name}</h3>

        <p className="vendor-location">
          <MapPin size={13} />
          {address}
        </p>

        {rating && (
          <p className="vendor-rating">
            <Star size={14} fill="currentColor" />
            {rating}
          </p>
        )}

        <div className="vendor-bottom">
          <span>
            {price !== null && price !== "" ? (
              <>
                From <strong>{money(price)}</strong>
              </>
            ) : contactUrl ? (
              <a
                href={contactUrl}
                className="vendor-contact-link"
                target={links.phone ? undefined : "_blank"}
                rel={links.phone ? undefined : "noopener noreferrer"}
              >
                Contact for pricing
              </a>
            ) : (
              "Contact details unavailable"
            )}
          </span>

          <div className="vendor-actions">
            {links.phone && (
              <a
                href={links.phone}
                className="call-button"
                aria-label={`Call ${name}`}
                title="Call vendor"
              >
                <Phone size={17} />
              </a>
            )}

            {links.website && (
              <a
                href={links.website}
                className="call-button"
                target="_blank"
                rel="noopener noreferrer"
                aria-label={`Visit ${name} website`}
                title="Visit website"
              >
                <ArrowRight size={17} />
              </a>
            )}

            <a
              href={links.map}
              className="call-button"
              target="_blank"
              rel="noopener noreferrer"
              aria-label={`Find ${name} on Google Maps`}
              title="View on map"
            >
              <MapPin size={17} />
            </a>
          </div>
        </div>
      </div>
    </article>
  );
}


function VendorsSection({ services }) {
  const [selected, setSelected] = useState("all");

  const available = categories.flatMap((category) => {
    const service = services?.[category.key] || {};

    // Include all three API result arrays.
    const candidates = [
      ...(Array.isArray(service.qualified_vendors)
        ? service.qualified_vendors
        : []),
      ...(Array.isArray(service.unpriced_vendors)
        ? service.unpriced_vendors
        : []),
      ...(Array.isArray(service.results) ? service.results : []),
    ];

    // Remove duplicate vendors.
    const seen = new Set();

    const uniqueVendors = candidates.filter((vendor) => {
      const identity =
        vendor.source_url ||
        vendor.website ||
        (vendor.osm_type && vendor.osm_id
          ? `${vendor.osm_type}-${vendor.osm_id}`
          : vendor.name?.toLowerCase());

      if (!identity || seen.has(identity)) return false;

      seen.add(identity);
      return true;
    });

    // Show a maximum of five vendors per category.
    return uniqueVendors.slice(0, 5).map((vendor) => ({
      vendor,
      category: category.label,
      key: category.key,
    }));
  });

  const visible =
    selected === "all"
      ? available
      : available.filter((item) => item.key === selected);

  const getCategoryCount = (key) =>
    available.filter((item) => item.key === key).length;

  return (
    <section className="panel vendors-panel" id="vendors">
      <div className="panel-heading vendors-heading">
        <h2>
          <Bookmark size={21} /> Recommended Vendors
        </h2>
        <a href="#vendors">
          View All Vendors <ArrowRight size={15} />
        </a>
      </div>

      <div className="vendor-filters">
        <button
          className={selected === "all" ? "filter active" : "filter"}
          onClick={() => setSelected("all")}
        >
          All ({available.length})
        </button>

        {categories.map(({ key, label, icon: Icon }) => (
          <button
            key={key}
            className={selected === key ? "filter active" : "filter"}
            onClick={() => setSelected(key)}
          >
            <Icon size={14} />
            {label} ({getCategoryCount(key)})
          </button>
        ))}
      </div>

      {visible.length ? (
        <div className="vendor-grid">
          {visible.map((item) => (
            <VendorCard
              key={`${item.key}-${item.vendor.osm_type || ""}-${
                item.vendor.osm_id || item.vendor.source_url || item.vendor.name
              }`}
              vendor={item.vendor}
              category={item.category}
            />
          ))}
        </div>
      ) : (
        <div className="empty-vendors">
          <Users size={34} />
          <strong>No vendor recommendations yet</strong>
          <span>
            Enter your event details above. EventPilot will search for vendors
            based on your request.
          </span>
        </div>
      )}
    </section>
  );
}

function MobileNav({ active, setActive }) {
  const items = [
    { label: "Home", icon: House },
    { label: "Budget", icon: Layers },
    { label: "Vendors", icon: Users },
    { label: "Map", icon: MapPin },
    { label: "Assistant", icon: Sparkles },
  ];
  return (
    <nav className="mobile-bottom-nav">
      {items.map(({ label, icon: Icon }) => (
        <button
          key={label}
          className={
            active === label ? "mobile-nav-item active" : "mobile-nav-item"
          }
          onClick={() => setActive(label)}
        >
          <Icon size={21} />
          <span>{label}</span>
        </button>
      ))}
    </nav>
  );
}

export default function App() {
  const [prompt, setPrompt] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [result, setResult] = useState(null);
  const [active, setActive] = useState("Overview");
  const [mobileMenu, setMobileMenu] = useState(false);

  async function planEvent(event) {
    event.preventDefault();
    if (prompt.trim().length < 5) return;
    setLoading(true);
    setError("");
    try {
      const response = await fetch(`${API_BASE}/api/events/plan`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ user_input: prompt.trim() }),
      });
      const data = await response.json();
      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Unable to plan this event.",
        );
      }
      setResult(data);
    } catch (err) {
      setError(
        err.message ||
          "Could not connect to EventPilot API. Check that the backend is running.",
      );
    } finally {
      setLoading(false);
    }
  }

  const event = result?.event_request || {};
  const budgetPlan = result?.budget_plan;
  const totalBudget = readValue(
    budgetPlan,
    ["total_budget", "total", "budget"],
    readValue(event, ["budget", "total_budget"], null),
  );

  return (
    <div className="app-shell" id="home">
      <Header onMenu={() => setMobileMenu(true)} />
      <Sidebar
        active={active}
        setActive={setActive}
        open={mobileMenu}
        onClose={() => setMobileMenu(false)}
      />
      <main className="main-content">
        <Hero
          prompt={prompt}
          setPrompt={setPrompt}
          onSubmit={planEvent}
          loading={loading}
        />
        {error && (
          <div className="error-banner" role="alert">
            {error}
          </div>
        )}
        {result?.message && (
          <div className="success-message">{result.message}</div>
        )}
        <SummaryCards event={event} budget={totalBudget} />
        <BudgetSection budgetPlan={budgetPlan} />
        <VendorsSection services={result?.services || {}} />
        <footer className="footer">
          Made with <Heart size={13} fill="currentColor" /> by EventPilot AI
        </footer>
      </main>
      <MobileNav
        active={active === "Overview" ? "Home" : active}
        setActive={setActive}
      />
    </div>
  );
}
