export function getInitialPage(search) {
  const requestedPage = new URLSearchParams(search).get("page");
  if (requestedPage === "admin") return "checkingAdmin";
  return requestedPage === "login" ? "login" : "home";
}

export function withoutPageQuery(href) {
  const url = new URL(href);
  url.searchParams.delete("page");
  return `${url.pathname}${url.search}${url.hash}`;
}
