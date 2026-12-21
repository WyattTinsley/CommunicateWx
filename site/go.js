// Share pages (map-gfs-snow_tot.html): send the visitor on to the map, keeping the exact hour/run from the link.
// Each part of the #hash is re-encoded so only plain map settings ever reach the address bar (Models decodes them).
(function(){var d=(document.body.getAttribute("data-go")||"models.html").split("#")[0],h="";
  try{h=decodeURIComponent(location.hash.slice(1)).split("/").map(encodeURIComponent).join("/")}catch(e){}
  location.replace(h?d+"#"+h:document.body.getAttribute("data-go")||"models.html")})();
