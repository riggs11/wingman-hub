"use strict";
// The page only reads. Publishing hands a small request to GitHub's own site, which does the sign-in and the saving.
const REPO = "riggs11/wingman-hub", API = `https://api.github.com/repos/${REPO}/contents/`;
const MAX = { skins: 6, news: 2, videos: 8 };
const $ = s => document.querySelector(s), mk = (t, p = {}, ...k) => { const e = Object.assign(document.createElement(t), p); e.append(...k); return e; };
let D = { skins: [], news: [], videos: [] }, base = "", changed = false, best = [];
const msg = (text, bad, ...more) => { $("#msg").className = bad ? "bad" : ""; $("#msg").replaceChildren(text, ...more); };
const touch = () => { changed = true; $("#publish").disabled = false; msg("Not published yet."); };
async function file(name) {
    const r = await fetch(API + name + "?ref=main&t=" + Date.now(), { headers: { Accept: "application/vnd.github+json" } });
    if (r.status === 403 || r.status === 429) throw Error("GitHub is limiting requests from your connection. Try again in an hour.");
    if (!r.ok) throw Error("GitHub didn't answer. Try again.");
    const f = await r.json(), bytes = Uint8Array.from(atob(f.content.replace(/\s/g, "")), c => c.charCodeAt(0));
    return { data: JSON.parse(new TextDecoder().decode(bytes)), sha: f.sha };
}
const move = (list, i, by) => { const j = i + by; if (j < 0 || j >= list.length) return; [list[i], list[j]] = [list[j], list[i]]; touch(); draw(); };
const tools = (list, i, name) => {
    const b = (text, label, click, cls = "") => { const x = mk("button", { type: "button", textContent: text, className: cls, onclick: click }); x.setAttribute("aria-label", `${label}: ${name}`); return x; };
    return mk("div", { className: "tools" }, b("←", "Move earlier", () => move(list, i, -1)), b("→", "Move later", () => move(list, i, 1)), b("Remove", "Remove", () => { list.splice(i, 1); touch(); draw(); }, "x"));
};
const field = (label, item, key, most, tag = "input") => mk("label", {}, label, mk(tag, { value: item[key] || "", maxLength: most, oninput() { item[key] = this.value; touch(); } }));
function draw() {
    for (const [id, k] of [["#nv", "videos"], ["#nn", "news"], ["#ns", "skins"]]) $(id).textContent = `${D[k].length} of ${MAX[k]}`;
    $("#addnews").disabled = D.news.length >= MAX.news;
    $("#videos").replaceChildren(...D.videos.map((v, i) => mk("div", { className: "card v" }, mk("img", { src: v.image, alt: "" }), mk("p", { textContent: v.title }), mk("p", { className: "mu", textContent: v.channel }), tools(D.videos, i, v.title))));
    $("#news").replaceChildren(...D.news.map((n, i) => mk("div", { className: "card" }, field("Title", n, "title", 90), field("Text", n, "text", 260, "textarea"), field("Link (deckcrewteam.org, YouTube, Discord, Nexus, GitHub)", n, "url", 400), tools(D.news, i, n.title || "news post"))));
    $("#skins").replaceChildren(...D.skins.map((s, i) => mk("div", { className: "card" }, mk("img", { src: s.small, alt: "" }), field("Plane", s, "plane", 24), field("Skin name", s, "name", 40), mk("p", { className: "mu", textContent: `by ${s.author}, ${s.likes} likes` }), tools(D.skins, i, s.name || "skin"))));
    $("#top").replaceChildren(...best.map(s => {
        const on = D.skins.some(x => x.url === s.url);
        const b = mk("button", { type: "button", className: "pick", onclick: () => {
            if (on) D.skins = D.skins.filter(x => x.url !== s.url);
            else if (D.skins.length >= MAX.skins) return msg("Six skins is the most. Remove one first.", true);
            else D.skins.push({ ...s, plane: "", name: "" });
            const y = scrollY; touch(); draw(); scrollTo(0, y);
            if (!on) msg("Added. Fill in its plane and skin name above.");
        } }, mk("img", { src: s.small, alt: "", loading: "lazy" }), mk("span", { textContent: s.about || "No description" }), mk("span", { className: "mu", textContent: `by ${s.author}, ${s.likes} likes` }));
        b.setAttribute("aria-pressed", on);
        return b;
    }));
}
function videoId(text) {
    let u; try { u = new URL(text.includes("://") ? text : "https://" + text); } catch { return ""; }
    const host = u.hostname.replace(/^(www|m)\./, ""), parts = u.pathname.split("/").filter(Boolean);
    const id = host === "youtu.be" ? parts[0] : host !== "youtube.com" ? "" : parts[0] === "watch" ? u.searchParams.get("v") : ["shorts", "live", "embed"].includes(parts[0]) ? parts[1] : "";
    return /^[\w-]{11}$/.test(id || "") ? id : "";
}
$("#add").onsubmit = async e => {
    e.preventDefault();
    const id = videoId($("#yt").value.trim());
    if (!id) return msg("That isn't a link to a YouTube video.", true);
    if (D.videos.some(v => v.id === id)) return msg("That video is already on the list.", true);
    if (D.videos.length >= MAX.videos) return msg("Eight videos is the most. Remove one first.", true);
    try {
        const r = await fetch("https://www.youtube.com/oembed?format=json&url=" + encodeURIComponent("https://www.youtube.com/watch?v=" + id));
        if (!r.ok) throw 0;
        const d = await r.json();
        D.videos.unshift({ id, title: d.title, channel: d.author_name, image: `https://i.ytimg.com/vi/${id}/hqdefault.jpg` });
        $("#yt").value = ""; touch(); draw();
    } catch { msg("YouTube won't share that video. It may be private or deleted.", true); }
};
$("#addnews").onclick = () => { D.news.unshift({ title: "", text: "", url: "https://www.deckcrewteam.org/", date: Math.floor(Date.now() / 1000) }); touch(); draw(); };
let watching = 0;
$("#publish").onclick = () => {
    if (!D.skins.length) return msg("Choose at least one skin.", true);
    if (D.skins.some(s => !s.plane.trim() || !s.name.trim())) return msg("Every skin needs its plane and name.", true);
    if (D.news.some(n => !n.title.trim() || !/^https:\/\/\S+$/.test(n.url.trim()))) return msg("Every news post needs a title and a link that starts with https://", true);
    const ask = { base, skins: D.skins.map(s => ({ url: s.url, plane: s.plane.trim(), name: s.name.trim() })), videos: D.videos.map(v => v.id),
        news: D.news.map(n => ({ title: n.title.trim(), text: (n.text || "").trim(), url: n.url.trim(), date: n.date || Math.floor(Date.now() / 1000) })) };
    const name = new Date().toISOString().replace(/\D/g, "").slice(0, 14) + "-" + Math.random().toString(36).slice(2, 8);
    const url = `https://github.com/${REPO}/new/main?filename=${encodeURIComponent(`requests/${name}.json`)}&value=${encodeURIComponent(JSON.stringify(ask, null, 1))}`;
    if (url.length > 7500) return msg("The news text is too long to send in one go. Shorten it a little.", true);
    const link = mk("a", { href: url, target: "_blank", rel: "noopener", textContent: "Open GitHub again" });
    window.open(url, "_blank", "noopener");
    msg("In the GitHub tab: sign in, press Commit changes, then Commit changes again. This page tells you when it's done. ", false, link);
    watch(name, ++watching);
};
async function watch(name, turn) {
    for (let i = 0; i < 24; i++) {
        await new Promise(r => setTimeout(r, i < 12 ? 15000 : 30000));
        if (turn !== watching) return;
        let last; try { last = (await file("last.json")).data; } catch { continue; }
        if (last.request !== name) continue;
        if (!last.ok) return msg("Not published: " + last.text, true);
        try { await load(); } catch { }
        return msg("Published. Everyone sees it within about 35 minutes.");
    }
    msg("No answer from GitHub yet. If you did press Commit changes, reload this page in a few minutes to check.", true);
}
async function load() {
    const now = await file("hub.json");
    D = { skins: now.data.skins || [], news: now.data.news || [], videos: now.data.videos || [] }; base = now.sha; changed = false; $("#publish").disabled = true;
    draw();
}
addEventListener("beforeunload", e => { if (changed) e.preventDefault(); });
(async () => {
    try { await load(); msg(""); } catch (e) { return msg(e.message, true); }
    try { best = (await (await fetch(`https://raw.githubusercontent.com/${REPO}/main/docs/top.json`, { cache: "no-store" })).json()).skins; draw(); }
    catch { msg("Couldn't load this month's skins. Everything else works.", true); }
})();
