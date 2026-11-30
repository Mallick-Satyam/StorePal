const cityLanguages = {
    "hi-IN": ["delhi", "new delhi", "lucknow", "kanpur", "varanasi", "agra", "jaipur", "patna", "bhopal", "indore", "ranchi", "dehradun", "gwalior", "gorakhpur"],
    "bn-IN": ["kolkata", "calcutta", "howrah", "asansol", "durgapur", "siliguri", "bardhaman"],
    "pa-IN": ["amritsar", "ludhiana", "jalandhar", "patiala", "bathinda", "mohali", "chandigarh"],
    "ta-IN": ["chennai", "madras", "coimbatore", "madurai", "salem", "tiruchirappalli", "trichy", "tirunelveli", "erode", "vellore"],
    "te-IN": ["hyderabad", "warangal", "vijayawada", "visakhapatnam", "vizag", "guntur", "tirupati", "kakinada", "nellore"],
    "kn-IN": ["bengaluru", "bangalore", "mysuru", "mysore", "hubballi", "hubli", "mangaluru", "mangalore", "belagavi", "dharwad"],
    "ml-IN": ["kochi", "cochin", "thiruvananthapuram", "trivandrum", "kozhikode", "calicut", "thrissur", "kollam", "kannur", "palakkad"],
};
export function setupProfile(language, onLanguageChange) {
    const byId = (id) => document.getElementById(id);
    const setup = byId("setup");
    const dashboard = byId("dashboard");
    const shop = byId("shop-name");
    const city = byId("shop-city");
    const owner = byId("owner-name");
    const choice = byId("setup-language");
    const hint = byId("language-hint");
    const fields = [shop, city, owner];
    let profile;
    try {
        const saved = JSON.parse(localStorage.getItem("storepal-profile") || "null");
        if (saved && [saved.shop, saved.city, saved.owner].every(value => typeof value === "string" && value.trim()))
            profile = saved;
    }
    catch { /* Start setup if stored data is unreadable. */ }
    choice.replaceChildren(...Array.from(language.options, option => new Option(option.text, option.value)));
    let manuallySelected = false;
    function showDashboard(saved) {
        byId("shop-heading").textContent = saved.shop;
        byId("shop-location").textContent = saved.city;
        byId("owner-greeting").textContent = `Hi, ${saved.owner}. Record a sale, check stock, or ask what to order.`;
        setup.hidden = true;
        dashboard.hidden = false;
        byId("voice-settings").hidden = false;
    }
    function showSetup(editing) {
        shop.value = profile?.shop ?? "";
        city.value = profile?.city ?? "";
        owner.value = profile?.owner ?? "";
        choice.value = language.value;
        manuallySelected = false;
        fields.forEach(field => field.setCustomValidity(""));
        hint.textContent = "Choose the language you use at the counter.";
        byId("profile-cancel").hidden = !editing;
        byId("profile-save").textContent = editing ? "Save shop details" : "Start using Storepal";
        dashboard.hidden = true;
        byId("voice-settings").hidden = true;
        setup.hidden = false;
        shop.focus();
    }
    choice.onchange = () => {
        manuallySelected = true;
        hint.textContent = "You can change this later from the dashboard.";
    };
    function suggestLanguage() {
        if (manuallySelected)
            return;
        const key = city.value.trim().toLowerCase().split(",")[0].trim();
        const suggestion = Object.entries(cityLanguages).find(([, cities]) => cities.includes(key))?.[0];
        choice.value = suggestion ?? language.value;
        hint.textContent = suggestion
            ? `Suggested for ${city.value.trim()}. Change it if you prefer another language.`
            : "Choose the language you use at the counter.";
    }
    city.oninput = suggestLanguage;
    for (const field of fields)
        field.addEventListener("input", () => field.setCustomValidity(""));
    byId("profile-form").onsubmit = event => {
        event.preventDefault();
        for (const field of fields) {
            if (!field.value.trim()) {
                field.setCustomValidity("Enter a value for this field.");
                field.reportValidity();
                return;
            }
        }
        const saved = { shop: shop.value.trim(), city: city.value.trim(), owner: owner.value.trim() };
        localStorage.setItem("storepal-profile", JSON.stringify(saved));
        profile = saved;
        language.value = choice.value;
        onLanguageChange();
        showDashboard(saved);
    };
    byId("edit-profile").onclick = () => showSetup(true);
    byId("profile-cancel").onclick = () => { if (profile)
        showDashboard(profile); };
    if (profile)
        showDashboard(profile);
    else
        showSetup(false);
}
