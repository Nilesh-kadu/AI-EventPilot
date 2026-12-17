
import folium


def create_venue_map(latitude, longitude, venues):
    venue_map = folium.Map(
        location=[latitude, longitude],
        zoom_start=13,
        tiles="OpenStreetMap"
    )

    # User's searched location
    folium.Marker(
        [latitude, longitude],
        popup="Your searched location",
        tooltip="Search location",
        icon=folium.Icon(color="blue", icon="home")
    ).add_to(venue_map)

    # Venue markers
    for venue in venues:
        popup_html = f"""
        <b>{venue['name']}</b><br>
        Distance: {venue['distance_km']} km<br>
        Category: {venue['category']}<br>
        Phone: {venue['phone'] or 'Not available'}
        """

        folium.Marker(
            location=[
                venue["latitude"],
                venue["longitude"]
            ],
            popup=folium.Popup(popup_html, max_width=300),
            tooltip=venue["name"],
            icon=folium.Icon(color="green", icon="building")
        ).add_to(venue_map)

    return venue_map
