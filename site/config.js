// Adresses du site, au même endroit pour toutes les pages.
// En local (localhost) : les ports de développement. En production : des sous-domaines
// du domaine qui sert le site (www.exemple.com -> demo.exemple.com et api.exemple.com),
// sauf si PRODUCTION les fixe explicitement.
// Site seul (SITE_ONLY, ou toute adresse en .github.io) : ni démo ni API en ligne ; les liens
// vers la démo sont masqués et le conseiller donne la règle générale avec un renvoi vers Contact.
{
  // Adresse de contact affichée par la page Contact ; vide tant que l'équipe ne l'a pas choisie.
  const CONTACT_EMAIL = "";
  // Vrai tant que la démo et l'API ne sont pas en ligne (site sur GitHub Pages) ; faux avec deploy/.
  const SITE_ONLY = true;
  const PRODUCTION = { demo: "", api: "" };
  const LOCAL = { demo: "http://localhost:5178/", api: ["http://localhost:8002", "http://localhost:8000"] };

  const host = location.hostname;
  const local = !host || host === "localhost" || host === "127.0.0.1";
  const siteOnly = !local && (SITE_ONLY || host.endsWith(".github.io"));
  const domain = host.replace(/^www\./, "");
  const demo = local ? LOCAL.demo : siteOnly ? "" : PRODUCTION.demo || `https://demo.${domain}/`;
  const api = local ? LOCAL.api : siteOnly ? [] : [PRODUCTION.api || `https://api.${domain}`];

  window.STOCHASTIQ = { local, siteOnly, demo, api, contactEmail: CONTACT_EMAIL };
  if (siteOnly) document.documentElement.classList.add("no-demo");
  else document.querySelectorAll("a[data-demo]").forEach((a) => { a.href = demo; });
}
