
import streamlit as st

from services.location_service import get_location_coordinates
from services.venue_search import search_venues
from services.map_service import create_venue_map
from streamlit_folium import st_folium


st.set_page_config(
    page_title="AI EventPilot",
    page_icon="🎉",
    layout="wide"
)

# Initialize persistent session state
if "venues" not in st.session_state:
    st.session_state.venues = []

if "coordinates" not in st.session_state:
    st.session_state.coordinates = None

if "searched_location" not in st.session_state:
    st.session_state.searched_location = ""

if "search_error" not in st.session_state:
    st.session_state.search_error = None


st.title("🎉 AI EventPilot")
st.caption("Your intelligent event planning assistant")

st.divider()

st.subheader("Find Event Venues")

with st.form("venue_search_form"):

    location = st.text_input(
        "Event location",
        placeholder="Example: Nagpur, Maharashtra",
        value=st.session_state.searched_location
    )

    radius = st.slider(
        "Search radius (km)",
        min_value=1,
        max_value=100,
        value=10
    )

    submitted = st.form_submit_button(
        "Find Nearby Venues",
        type="primary"
    )


# Perform search only when the form is submitted
if submitted:

    st.session_state.venues = []
    st.session_state.coordinates = None
    st.session_state.search_error = None

    if not location.strip():
        st.session_state.search_error = "Please enter a location."

    else:
        try:
            with st.spinner("Finding location..."):

                coordinates = get_location_coordinates(location)

            st.session_state.coordinates = coordinates
            st.session_state.searched_location = location

            with st.spinner("Searching nearby venues..."):

                venues = search_venues(
                    coordinates["latitude"],
                    coordinates["longitude"],
                    radius
                )

            st.session_state.venues = venues

        except Exception as error:
            st.session_state.search_error = str(error)


# Display errors outside the search button block
if st.session_state.search_error:
    st.error(st.session_state.search_error)


# Display location and results persistently
if st.session_state.coordinates:

    st.success(
        "Location found: "
        + st.session_state.coordinates["display_name"]
    )

    venues = st.session_state.venues

    if venues:

        st.subheader(f"Found {len(venues)} venue candidates")

        venue_map = create_venue_map(
            st.session_state.coordinates["latitude"],
            st.session_state.coordinates["longitude"],
            venues
        )

        st_folium(
            venue_map,
            width=None,
            height=550,
            use_container_width=True,
            key="eventpilot_venue_map"
        )

        st.subheader("Venue Details")

        for index, venue in enumerate(venues, start=1):

            with st.expander(
                f"{index}. {venue['name']} "
                f"— {venue['distance_km']} km"
            ):

                st.write(
                    f"**Category:** {venue['category']}"
                )

                st.write(
                    f"**Phone:** "
                    f"{venue['phone'] or 'Not available'}"
                )

                st.write(
                    f"**Website:** "
                    f"{venue['website'] or 'Not available'}"
                )

                st.caption("Source: OpenStreetMap")

    else:
        st.info(
            "No mapped venue candidates found for this search."
        )
