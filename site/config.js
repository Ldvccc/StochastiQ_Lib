// Adresses du site, au même endroit pour toutes les pages.
// En local (localhost) : les ports de développement. En production : des sous-domaines
// du domaine qui sert le site (www.exemple.com -> demo.exemple.com et api.exemple.com),
// sauf si PRODUCTION les fixe explicitement.
{
  // Adresse de contact affichée par la page Contact ; vide tant que l'équipe ne l'a pas choisie.
  const CONTACT_EMAIL = "";
  const PRODUCTION = { demo: "", api: "" };
  const LOCAL = { demo: "http://localhost:5178/", api: ["http://localhost:8002", "http://localhost:8000"] };

  const host = location.hostname;
  const local = !host || host === "localhost" || host === "127.0.0.1";
  const domain = host.replace(/^www\./, "");
  const demo = local ? LOCAL.demo : PRODUCTION.demo || `https://demo.${domain}/`;
  const api = local ? LOCAL.api : [PRODUCTION.api || `https://api.${domain}`];

  window.STOCHASTIQ = { local, demo, api, contactEmail: CONTACT_EMAIL };
  document.querySelectorAll("a[data-demo]").forEach((a) => { a.href = demo; });
}
