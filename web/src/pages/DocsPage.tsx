import { useEffect } from "react";
import { Link, NavLink, Navigate, useParams } from "react-router-dom";

import { DESKTOP } from "../components/Layout";
import { useProject } from "../components/ProjectContext";
import { DOC_ARTICLES, DOC_GROUPS, findArticle } from "../lib/docs";

/** Documentation intégrée : sommaire à gauche, article à droite, article précédent et suivant en bas. */
export function DocsPage() {
  const { slug } = useParams();
  const { project } = useProject();
  const base = `/projects/${project.id}`;
  const article = findArticle(slug);

  useEffect(() => {
    document.querySelector("main.content")?.scrollTo?.({ top: 0 });
  }, [slug]);

  if (!slug) return <Navigate to={`${base}/docs/${DOC_ARTICLES[0].slug}`} replace />;
  if (!article) return <Navigate to={`${base}/docs`} replace />;

  const index = DOC_ARTICLES.indexOf(article);
  const previous = DOC_ARTICLES[index - 1];
  const next = DOC_ARTICLES[index + 1];

  return (
    <div className="docs">
      <nav className="docs-nav" aria-label="Documentation">
        {DOC_GROUPS.map((group) => (
          <div key={group} style={{ display: "contents" }}>
            <div className="group-label">{group}</div>
            {DOC_ARTICLES.filter((a) => a.group === group).map((a) => (
              <NavLink key={a.slug} to={`${base}/docs/${a.slug}`}>
                {a.title}
              </NavLink>
            ))}
          </div>
        ))}
      </nav>
      <article className="doc" aria-labelledby="doc-title">
        <p className="eyebrow">{article.group}</p>
        <h1 id="doc-title">{article.title}</h1>
        {article.body({ base, desktop: DESKTOP })}
        <nav className="doc-pager" aria-label="Previous and next article">
          {previous && (
            <Link to={`${base}/docs/${previous.slug}`}>
              <small>Previous</small>
              {previous.title}
            </Link>
          )}
          {next && (
            <Link className="next" to={`${base}/docs/${next.slug}`}>
              <small>Next</small>
              {next.title}
            </Link>
          )}
        </nav>
      </article>
    </div>
  );
}
