function checkPosition() {
  const salleLat = 4.05; // exemple
  const salleLon = 9.70;
  const rayon = 0.05; // ~50m

  navigator.geolocation.getCurrentPosition(function(pos) {
    const lat = pos.coords.latitude;
    const lon = pos.coords.longitude;

    const distance = Math.sqrt(Math.pow(lat - salleLat, 2) + Math.pow(lon - salleLon, 2));
    const status = document.getElementById('status');

    if (distance <= rayon) {
      status.innerText = "✅ Présence validée";
    } else {
      status.innerText = "❌ Hors périmètre";
    }
  }, function() {
    document.getElementById('status').innerText = "Erreur de géolocalisation";
  });
}
