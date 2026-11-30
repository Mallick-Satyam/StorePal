import { stopAfterSilence, wavRecording } from "./voice.js";
import { regionalReply } from "./locales.js";
import { setupProfile } from "./profile.js";
const element = (id) => document.getElementById(id);
const command = element("text");
const language = element("language");
const mic = element("mic");
const draftView = element("draft");
const reply = element("response");
const money = (paise) => new Intl.NumberFormat("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 }).format(paise / 100);
const labels = { sale: "Sale", delivery: "Delivery", request: "Customer request", purchase: "Purchase draft", product: "New product" };
const translate = (en, hi, ta) => {
    const translations = { "hi-IN": hi, "ta-IN": ta };
    return translations[language.value] || regionalReply(language.value, en);
};
let store;
let draft;
let transcript = "";
let operation = "";
let busy = false;
let configured = false;
let voiceProvider = "browser";
const speechWindow = window;
const BrowserSpeech = speechWindow.SpeechRecognition ?? speechWindow.webkitSpeechRecognition;
let recognizer;
let preferBrowser = false;
language.value = localStorage.getItem("storepal-language") || "en-IN";
if (!language.value)
    language.value = "en-IN";
function saveLanguage() {
    localStorage.setItem("storepal-language", language.value);
    preferBrowser = false;
}
language.onchange = saveLanguage;
setupProfile(language, saveLanguage);
async function api(path, value) {
    const binary = value instanceof Blob;
    const response = await fetch("/api/" + path, value === undefined ? undefined : {
        method: "POST", headers: { "Content-Type": binary ? "audio/wav" : "application/json" },
        body: binary ? value : JSON.stringify(value),
    });
    const data = await response.json();
    if (!response.ok)
        throw new Error(typeof data.detail === "string" ? data.detail : "Check the highlighted details and try again.");
    return data;
}
function node(tag, text, css) {
    const item = document.createElement(tag);
    item.textContent = text;
    if (css)
        item.className = css;
    return item;
}
function say(text) {
    reply.hidden = false;
    reply.textContent = text;
    if (!("speechSynthesis" in window))
        return;
    speechSynthesis.cancel();
    const voice = speechSynthesis.getVoices().find(v => v.lang === language.value)
        || speechSynthesis.getVoices().find(v => v.lang.split("-")[0] === language.value.split("-")[0]);
    if (!voice)
        return;
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = language.value;
    utterance.voice = voice;
    speechSynthesis.speak(utterance);
}
function error(err) {
    say(err instanceof Error ? err.message : "Something went wrong. Please retry.");
}
function render() {
    const sales = element("sales");
    sales.replaceChildren(node("strong", money(store.cash + store.upi), "total"), row("Cash", money(store.cash)), row("UPI", money(store.upi)));
    element("inventory").replaceChildren(...store.products.filter(p => p.threshold !== null).map(p => {
        const item = row(p.name, p.stock + " in stock");
        if (p.stock <= p.threshold)
            item.firstElementChild?.append(node("span", "Low stock", "low"));
        return item;
    }));
    element("history").replaceChildren(...(store.entries.length ? store.entries.map(entry => {
        const name = (id) => store.products.find(p => p.id === id)?.name ?? "Product";
        const products = entry.items.length
            ? entry.items.map(line => `${line.quantity} × ${name(line.product)}`).join(", ")
            : name(entry.product);
        const item = row(labels[entry.kind] + " · " + products, entry.kind === "sale" ? money(entry.amount) : String(entry.quantity));
        if (entry.kind === "sale") {
            const undo = node("button", "Undo", "quiet");
            undo.onclick = async () => {
                try {
                    store = await api("undo/" + entry.id, { operation_id: "undo-" + entry.id });
                    render();
                    say(translate("Sale reversed.", "बिक्री रद्द कर दी गई।", "விற்பனை ரத்து செய்யப்பட்டது."));
                }
                catch (err) {
                    error(err);
                }
            };
            item.append(undo);
        }
        return item;
    }) : [node("p", "Your confirmed entries will appear here.", "muted")]));
}
function row(left, right) {
    const item = node("div", "", "row");
    item.append(node("span", left + " "), node("strong", right));
    return item;
}
function product(item = draft) { return store.products.find(p => p.id === item?.product_id); }
function missing() {
    if (!draft)
        return "";
    if (draft.kind === "product") {
        if (!draft.name?.trim())
            return "What’s the product name?";
        if (!draft.price || draft.price < 1)
            return "What’s the selling price in rupees?";
        if (draft.stock === undefined || draft.stock < 0)
            return "How many units are currently in stock?";
        return "";
    }
    if (draft.items) {
        const incomplete = draft.items.findIndex(item => !store.products.some(p => p.id === item.product_id) || !Number.isInteger(item.quantity) || item.quantity < 1);
        if (incomplete !== -1)
            return `Check the product and quantity for item ${incomplete + 1}.`;
        return draft.payment ? "" : translate("Cash or UPI?", "नकद या यूपीआई?", "ரொக்கமா அல்லது யுபிஐயா?");
    }
    if (!product())
        return draft.candidates?.length
            ? translate("Which pack: ₹5 or ₹10?", "कौन सा पैकेट, ₹5 या ₹10?", "எந்த பாக்கெட், ₹5 அல்லது ₹10?")
            : translate("Which product?", "कौन सा सामान?", "எந்தப் பொருள்?");
    if (!draft.quantity)
        return translate("How many?", "कितने?", "எத்தனை?");
    if (draft.boxes && !draft.per_box)
        return translate("How many packets in each box?", "हर बॉक्स में कितने पैकेट हैं?", "ஒரு பெட்டியில் எத்தனை பாக்கெட்டுகள்?");
    if (draft.kind === "sale" && !draft.payment)
        return translate("Cash or UPI?", "नकद या यूपीआई?", "ரொக்கமா அல்லது யுபிஐயா?");
    return "";
}
function describe() {
    if (!draft)
        return;
    const needed = missing();
    if (needed) {
        say(needed);
        return;
    }
    if (draft.kind === "product") {
        const alias = draft.alias ? `, also called ${draft.alias}` : "";
        say(`Add ${draft.name} at ${money(draft.price)} with ${draft.stock} in stock${alias}? Say confirm to save.`);
        return;
    }
    if (draft.items) {
        const items = draft.items.map(line => ({ product: store.products.find(p => p.id === line.product_id), quantity: line.quantity }));
        const details = items.map(line => `${line.quantity} × ${line.product.name}`).join(", ");
        const total = money(items.reduce((sum, line) => sum + line.quantity * line.product.price, 0));
        const summary = `${details} · ${total} · ${draft.payment.toUpperCase()}`;
        say(translate(`Sale · ${summary}. Save?`, `${summary}। दर्ज करें?`, `${summary}. சேமிக்கவா?`));
        return;
    }
    const quantity = draft.quantity * (draft.boxes ? draft.per_box : 1);
    const name = product().name;
    const notes = draft.kind === "sale" ? " · " + money(product().price * quantity) + " · " + draft.payment.toUpperCase() : "";
    say(translate(`${labels[draft.kind]} · ${quantity} × ${name}${notes}. Save?`, `${quantity} × ${name}${notes}। दर्ज करें?`, `${quantity} × ${name}${notes}. சேமிக்கவா?`));
}
function showDraft() {
    draftView.replaceChildren();
    if (!draft)
        return;
    const card = node("div", "", "draft");
    card.append(node("strong", labels[draft.kind]));
    if (transcript)
        card.append(node("p", "Heard: " + transcript, "muted"));
    const field = (name, control, target = card) => {
        const label = node("label", name);
        label.append(control);
        target.append(label);
    };
    if (draft.kind === "product") {
        const current = draft;
        const name = document.createElement("input");
        name.value = current.name ?? "";
        name.maxLength = 80;
        name.onchange = () => { current.name = name.value.trim(); describe(); };
        field("Product name", name);
        for (const [label, key] of [["Selling price (₹)", "price"], ["Opening quantity", "stock"], ["Reorder at or below", "threshold"]]) {
            const input = document.createElement("input");
            const scale = key === "price" ? 100 : 1;
            input.type = "number";
            input.min = key === "price" ? "0.01" : "0";
            input.step = key === "price" ? "0.01" : "1";
            input.value = current[key] === undefined ? "" : String(current[key] / scale);
            input.onchange = () => {
                current[key] = input.value && input.validity.valid ? Math.round(input.valueAsNumber * scale) : undefined;
                describe();
            };
            field(label, input);
        }
        const alias = document.createElement("input");
        alias.value = current.alias ?? "";
        alias.maxLength = 80;
        alias.onchange = () => { current.alias = alias.value.trim(); describe(); };
        field("Also called (optional)", alias);
    }
    else {
        const numeric = (name, value, change, target = card) => {
            const input = document.createElement("input");
            input.type = "number";
            input.min = "1";
            input.value = String(value ?? "");
            input.onchange = () => { change(input.valueAsNumber > 0 && Number.isInteger(input.valueAsNumber) ? input.valueAsNumber : undefined); describe(); };
            field(name, input, target);
        };
        const current = draft;
        const items = current.items ?? [current];
        items.forEach((line, index) => {
            const target = current.items ? node("fieldset", "", "sale-line") : card;
            if (current.items)
                target.append(node("legend", `Item ${index + 1}`));
            const products = document.createElement("select");
            products.append(new Option("Choose product", ""));
            const options = line.candidates?.length ? store.products.filter(p => line.candidates.includes(p.id)) : store.products;
            for (const p of options)
                products.append(new Option(p.name, p.id));
            products.value = line.product_id || "";
            products.onchange = () => { line.product_id = products.value; delete line.candidates; showDraft(); describe(); };
            field("Product", products, target);
            numeric(current.boxes ? "Boxes" : "Quantity", line.quantity, value => { line.quantity = value; }, target);
            if (current.items) {
                if (items.length > 1) {
                    const remove = node("button", "Remove item", "quiet");
                    remove.onclick = () => { items.splice(index, 1); showDraft(); describe(); };
                    target.append(remove);
                }
                card.append(target);
            }
        });
        if (current.boxes)
            numeric("Units per box", current.per_box, value => { current.per_box = value; });
        if (draft.kind === "sale") {
            const add = node("button", "Add another item", "quiet");
            add.onclick = () => {
                current.items ??= [{ product_id: current.product_id, quantity: current.quantity, candidates: current.candidates }];
                if (current.items.length >= 20)
                    return;
                current.items.push({});
                showDraft();
                describe();
            };
            card.append(add);
            const payment = document.createElement("select");
            payment.append(new Option("Choose payment", ""), new Option("Cash", "cash"), new Option("UPI", "upi"));
            payment.value = draft.payment || "";
            payment.onchange = () => { draft.payment = payment.value; describe(); };
            field("Payment", payment);
        }
    }
    const actions = node("div", "", "actions");
    const save = node("button", "Confirm and save");
    save.onclick = () => void run(saveDraft);
    const cancel = node("button", "Cancel", "quiet");
    cancel.onclick = () => { if (!busy)
        clear(); };
    actions.append(save, cancel);
    card.append(actions);
    draftView.append(card);
}
function clear() {
    draft = undefined;
    transcript = "";
    operation = "";
    showDraft();
    say(translate("Draft cancelled.", "एंट्री रद्द कर दी गई।", "வரைவு ரத்து செய்யப்பட்டது."));
}
async function saveDraft() {
    if (!draft)
        return;
    if (missing()) {
        say(missing());
        return;
    }
    const isProduct = draft.kind === "product";
    store = isProduct ? await api("products", {
        name: draft.name, price: draft.price, stock: draft.stock, threshold: draft.threshold ?? 0,
        aliases: draft.alias ? [draft.alias] : [],
    }) : await api("commit", { draft, operation_id: operation });
    draft = undefined;
    transcript = "";
    operation = "";
    showDraft();
    render();
    say(isProduct ? "Product added. You can now sell it by name." :
        translate("Entry saved.", "एंट्री दर्ज हो गई।", "பதிவு சேமிக்கப்பட்டது."));
}
async function processText(text) {
    const result = await api("interpret", { text, draft });
    if (result.draft) {
        if (!draft || draft.kind !== result.draft.kind)
            operation = crypto.randomUUID();
        draft = result.draft;
        transcript = text;
        showDraft();
        describe();
    }
    else if (result.command === "confirm")
        await saveDraft();
    else if (result.command === "cancel")
        clear();
    else {
        const total = money(store.cash + store.upi);
        const cash = money(store.cash), upi = money(store.upi);
        const low = store.products.filter(p => p.threshold !== null && p.stock <= p.threshold).map(p => p.name).join(", ");
        const s = store.suggestion;
        if (result.command === "today")
            say(translate(`Recorded sales ${total}. Cash ${cash}, UPI ${upi}.`, `दर्ज बिक्री ${total}। नकद ${cash}, यूपीआई ${upi}।`, `பதிவான விற்பனை ${total}. ரொக்கம் ${cash}, யுபிஐ ${upi}.`));
        if (result.command === "stock")
            say(translate(low ? "Restock " + low : "No items are low.", low ? "फिर से मँगाएँ " + low : "कोई सामान कम नहीं है।", low ? "மீண்டும் வாங்கவும் " + low : "எந்தப் பொருளும் குறைவாக இல்லை."));
        if (result.command === "suggest")
            say(s.requests < 6 ? translate("More customer requests are needed before suggesting a trial.", "सुझाव देने के लिए और ग्राहक अनुरोध चाहिए।", "பரிந்துரைக்க இன்னும் வாடிக்கையாளர் கோரிக்கைகள் தேவை.") : translate(`${s.product} has ${s.requests} requests in the last seven days. Try ${s.quantity} packs. Sample cost ${money(s.cost)}, gross margin ${money(s.margin)} per pack.`, `${s.product} के लिए सात दिन में ${s.requests} माँगें। ${s.quantity} पैकेट आज़माएँ। नमूना लागत ${money(s.cost)}, प्रति पैकेट सकल मार्जिन ${money(s.margin)}।`, `${s.product} ஏழு நாட்களில் ${s.requests} கோரிக்கைகள். ${s.quantity} பாக்கெட்டுகள் முயற்சி செய்யுங்கள். மாதிரி செலவு ${money(s.cost)}, பாக்கெட்டுக்கு மொத்த லாபம் ${money(s.margin)}.`));
    }
}
async function run(work) {
    if (busy || !store)
        return;
    busy = true;
    element("voice-label").textContent = "Processing…";
    try {
        await work();
    }
    catch (err) {
        error(err);
    }
    finally {
        busy = false;
        updateVoice();
    }
}
let held = false;
let recorder;
let timer = 0;
let silenceTimer = 0;
function release() {
    if (!held)
        return;
    held = false;
    clearTimeout(timer);
    clearTimeout(silenceTimer);
    if (recorder?.state === "recording")
        recorder.stop();
    recognizer?.stop();
    updateVoice();
}
function updateVoice() {
    const active = held || Boolean(recorder || recognizer);
    mic.classList.toggle("recording", held);
    mic.setAttribute("aria-pressed", String(held));
    mic.setAttribute("aria-label", held ? "Stop recording" : "Start recording");
    element("voice-label").textContent = held ? "Listening…" : (busy || active ? "Processing…" : "Tap to speak");
    const available = (configured && typeof navigator.mediaDevices?.getUserMedia === "function"
        && typeof MediaRecorder !== "undefined") || Boolean(BrowserSpeech);
    mic.disabled = !store || busy || (!held && active) || !window.isSecureContext || !available;
    element("voice-note").textContent = !window.isSecureContext
        ? "Open over HTTPS or use your keyboard’s microphone."
        : mic.disabled && !busy && !active ? "Use your keyboard’s microphone or type below."
            : held ? "Stops automatically when you pause." : "Speak a sale, delivery, or question.";
}
function browserRecord() {
    if (!BrowserSpeech)
        return;
    const speech = new BrowserSpeech();
    let text = "";
    let failure = "";
    recognizer = speech;
    speech.lang = language.value;
    speech.onaudiostart = () => { silenceTimer = window.setTimeout(release, 3000); };
    speech.onspeechstart = () => clearTimeout(silenceTimer);
    speech.onspeechend = () => { silenceTimer = window.setTimeout(release, 2000); };
    speech.onresult = event => { text = event.results[0]?.[0]?.transcript.trim() || ""; };
    speech.onerror = event => { failure = event.error; };
    speech.onend = () => {
        recognizer = undefined;
        held = false;
        clearTimeout(timer);
        clearTimeout(silenceTimer);
        updateVoice();
        if (text && !failure) {
            command.value = text;
            void run(() => processText(text));
        }
        else {
            const unavailable = ["not-allowed", "service-not-allowed", "audio-capture", "network", "language-not-supported"].includes(failure);
            say(unavailable
                ? "Browser voice input is unavailable. Use your keyboard’s microphone or type below."
                : "I couldn’t hear that clearly. Tap to try again or type below.");
        }
    };
    try {
        speech.start();
        timer = window.setTimeout(release, 12000);
    }
    catch {
        recognizer = undefined;
        held = false;
        updateVoice();
        say("Couldn’t start the microphone. Use your keyboard’s microphone or type below.");
    }
}
async function record() {
    if (busy || held || recorder || recognizer || mic.disabled)
        return;
    held = true;
    window.speechSynthesis?.cancel();
    updateVoice();
    if (BrowserSpeech && (preferBrowser || !configured || !navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)) {
        browserRecord();
        return;
    }
    let stream;
    try {
        stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
        if (!held) {
            stream.getTracks().forEach(track => track.stop());
            return;
        }
        const recording = new MediaRecorder(stream);
        const activeStream = stream;
        const chunks = [];
        let stopMonitor;
        recorder = recording;
        recording.ondataavailable = e => { if (e.data.size)
            chunks.push(e.data); };
        recording.onstop = () => {
            stopMonitor?.();
            activeStream.getTracks().forEach(track => track.stop());
            recorder = undefined;
            held = false;
            clearTimeout(timer);
            void run(async () => {
                const wav = await wavRecording(new Blob(chunks, { type: recording.mimeType }));
                let result;
                try {
                    result = await api("transcribe?language=" + encodeURIComponent(language.value), wav);
                }
                catch (err) {
                    if (!BrowserSpeech || voiceProvider !== "wispr")
                        throw err;
                    preferBrowser = true;
                    say("Wispr Flow couldn’t process that clip. Tap again to try browser voice input, or type below.");
                    return;
                }
                command.value = result.text;
                await processText(result.text);
            });
        };
        recording.start();
        timer = window.setTimeout(release, 12000);
        try {
            stopMonitor = stopAfterSilence(activeStream, release);
        }
        catch {
            // Keep the recording limit if the browser cannot monitor audio levels.
        }
    }
    catch {
        held = false;
        recorder = undefined;
        stream?.getTracks().forEach(track => track.stop());
        updateVoice();
        say(translate("Microphone unavailable. Type or dictate into the command field.", "माइक उपलब्ध नहीं है। कमांड वाले बॉक्स में लिखें या बोलकर टाइप करें।", "மைக்ரோஃபோன் கிடைக்கவில்லை. கட்டளைப் பெட்டியில் தட்டச்சு செய்யுங்கள்."));
    }
}
mic.onclick = () => { if (held)
    release();
else
    void record(); };
element("add-product").onsubmit = event => {
    event.preventDefault();
    const form = element("add-product");
    const status = element("catalogue-status");
    const values = new FormData(form);
    void run(async () => {
        status.textContent = "";
        try {
            store = await api("products", {
                name: String(values.get("name") ?? ""),
                price: Math.round(Number(values.get("price")) * 100),
                stock: Number(values.get("stock")),
                threshold: Number(values.get("threshold")),
                aliases: String(values.get("aliases") ?? "").split(",").map(s => s.trim()).filter(Boolean),
            });
            render();
            showDraft();
            form.reset();
            status.textContent = "Product added. You can now use its name in a sale.";
        }
        catch (err) {
            status.textContent = err instanceof Error ? err.message : "Couldn’t save the product.";
        }
    });
};
element("command").onsubmit = e => {
    e.preventDefault();
    const text = command.value.trim();
    if (text)
        void run(async () => { await processText(text); command.value = ""; });
};
document.querySelectorAll("[data-text]").forEach(button => {
    button.onclick = () => void run(() => processText(button.dataset.text));
});
element("reset").onclick = () => {
    if (window.confirm("Reset the demo shop?"))
        void run(async () => {
            store = await api("reset", {});
            clear();
            render();
            say("Demo reset.");
        });
};
element("date").textContent = new Intl.DateTimeFormat("en-IN", { dateStyle: "full", timeZone: "Asia/Kolkata" }).format(new Date());
void Promise.all([api("state"), api("voice")]).then(([state, voice]) => {
    store = state;
    configured = voice.configured;
    voiceProvider = voice.provider;
    render();
    updateVoice();
}).catch(error);
