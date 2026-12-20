// VR2 Rentas — firma, conceptos de la proforma, fotos y pequeños ayudantes.
(function () {
  'use strict';

  // --- Firma dibujada ---
  document.querySelectorAll('canvas.pad').forEach(function (lienzo) {
    var ctx = lienzo.getContext('2d');
    var oculto = lienzo.nextElementSibling;
    var dibujando = false, hayTrazo = false;
    ctx.lineWidth = 2.5; ctx.lineCap = 'round'; ctx.lineJoin = 'round'; ctx.strokeStyle = '#111';

    function punto(ev) {
      var r = lienzo.getBoundingClientRect();
      return { x: (ev.clientX - r.left) * lienzo.width / r.width, y: (ev.clientY - r.top) * lienzo.height / r.height };
    }
    lienzo.addEventListener('pointerdown', function (ev) {
      dibujando = true; lienzo.setPointerCapture(ev.pointerId);
      var p = punto(ev); ctx.beginPath(); ctx.moveTo(p.x, p.y); ev.preventDefault();
    });
    lienzo.addEventListener('pointermove', function (ev) {
      if (!dibujando) return;
      var p = punto(ev); ctx.lineTo(p.x, p.y); ctx.stroke(); hayTrazo = true; ev.preventDefault();
    });
    ['pointerup', 'pointercancel'].forEach(function (n) {
      lienzo.addEventListener(n, function () { dibujando = false; if (hayTrazo) oculto.value = lienzo.toDataURL('image/png'); });
    });
    var limpiar = lienzo.parentElement.querySelector('[data-limpiar]');
    if (limpiar) limpiar.addEventListener('click', function () {
      ctx.clearRect(0, 0, lienzo.width, lienzo.height); hayTrazo = false; oculto.value = '';
    });
    var form = lienzo.closest('form');
    if (form && !oculto.hasAttribute('data-opcional')) form.addEventListener('submit', function (ev) {
      if (!oculto.value) { ev.preventDefault(); alert('Dibuja tu firma en el recuadro antes de continuar.'); }
    });
  });

  // --- Conceptos y total de la proforma ---
  var tabla = document.querySelector('[data-partidas]');
  if (tabla) {
    var total = document.querySelector('[data-total]');
    var sumar = function () {
      var s = 0;
      tabla.querySelectorAll('input[name=p_monto]').forEach(function (i) { s += parseFloat(i.value) || 0; });
      total.textContent = '$' + s.toLocaleString('en-US', { minimumFractionDigits: s % 1 ? 2 : 0, maximumFractionDigits: 2 });
    };
    tabla.addEventListener('input', sumar);
    tabla.addEventListener('click', function (ev) {
      if (!ev.target.matches('[data-quitar]')) return;
      var filas = tabla.querySelectorAll('tr');
      if (filas.length > 1) ev.target.closest('tr').remove();
      else filas[0].querySelectorAll('input').forEach(function (i) { i.value = ''; });
      sumar();
    });
    document.querySelector('[data-agregar]').addEventListener('click', function () {
      var nueva = tabla.querySelector('tr').cloneNode(true);
      nueva.querySelectorAll('input').forEach(function (i) { i.value = ''; });
      tabla.querySelector('tbody').appendChild(nueva);
    });
  }

  // --- Fotos: se reducen en el navegador y se envían como JPEG ---
  document.querySelectorAll('input[data-foto]').forEach(function (entrada) {
    entrada.addEventListener('change', function () {
      var archivo = entrada.files[0], oculto = entrada.nextElementSibling;
      if (!archivo) return;
      var img = new Image();
      img.onload = function () {
        var escala = Math.min(1, 1400 / Math.max(img.width, img.height));
        var c = document.createElement('canvas');
        c.width = Math.round(img.width * escala); c.height = Math.round(img.height * escala);
        var x = c.getContext('2d'); x.fillStyle = '#fff'; x.fillRect(0, 0, c.width, c.height);
        x.drawImage(img, 0, 0, c.width, c.height);
        oculto.value = c.toDataURL('image/jpeg', 0.82);
        URL.revokeObjectURL(img.src);
      };
      img.src = URL.createObjectURL(archivo);
    });
  });

  // --- Ayudantes ---
  document.addEventListener('click', function (ev) {
    var t = ev.target.closest('[data-confirm],[data-copiar],[data-imprimir],[data-servicio]');
    if (!t) return;
    if (t.hasAttribute('data-confirm') && !confirm(t.getAttribute('data-confirm'))) ev.preventDefault();
    if (t.hasAttribute('data-imprimir')) window.print();
    if (t.hasAttribute('data-copiar')) {
      navigator.clipboard.writeText(t.getAttribute('data-copiar')).then(function () { t.textContent = 'Enlace copiado'; });
    }
    if (t.hasAttribute('data-servicio')) {
      var sel = document.getElementById('tipo-cot');
      if (sel) sel.value = t.getAttribute('data-servicio');
    }
  });
  var aviso = document.getElementById('aviso');
  if (aviso) aviso.scrollIntoView({ block: 'center' });
})();
