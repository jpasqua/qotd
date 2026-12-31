(() => {
  const params = new URLSearchParams(location.search);
  const licenseClass = params.get('class');
  const name = params.get('figure');
  const figure = document.getElementById('figure');
  const error = document.getElementById('error');
  if (!['technician', 'general', 'extra'].includes(licenseClass)
      || !name || !/^[\w.-]+\.(png|jpe?g|gif|webp)$/i.test(name)) {
    error.hidden = false;
    return;
  }
  const url = `figures/${encodeURIComponent(licenseClass)}/${encodeURIComponent(name)}`;
  figure.addEventListener('error', () => {
    document.getElementById('figure-container').hidden = true;
    error.hidden = false;
  });
  document.getElementById('full-size').href = url;
  document.getElementById('figure-container').hidden = false;
  figure.src = url;
})();
