// spa-shop: the footer exists only after this script runs, like a JavaScript-built store
// (licious.in has no links in its HTML). Discovery reads raw HTML, so it finds no links;
// capture sees the rendered page (M9 B1).
const footer = document.createElement('footer');
footer.innerHTML = '<nav>'
  + '<a href="/privacy-policy.html">Privacy policy</a> '
  + '<a href="/contact.html">Contact us</a> '
  + '<a href="/grievance.html">Grievance officer</a> '
  + '<a href="/blocked.html">Archived page</a> '
  + '<a href="/catalogue.pdf">Catalogue (PDF)</a>'
  + '</nav>';
document.body.appendChild(footer);
