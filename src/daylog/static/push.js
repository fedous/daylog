// Il pulsante delle notifiche: iscrive questo browser alle notifiche push, o lo toglie.
// L'iscrizione la fa il browser con il suo servizio push (Chrome con Google); a daylog ne mandiamo
// una copia, perché i job della mattina e della sera sappiano dove scrivere.
(async () => {
  const sezione = document.getElementById("notifiche");
  const pulsante = sezione.querySelector("button");
  const stato = sezione.querySelector("[role=status]");

  if (!("serviceWorker" in navigator) || !("PushManager" in window)) {
    stato.textContent = "Questo browser non supporta le notifiche.";
    return;
  }

  async function manda(metodo, dati) {
    const risposta = await fetch("/push/subscriptions", {
      method: metodo,
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(dati)
    });
    if (!risposta.ok) {
      throw new Error(`risposta ${risposta.status}`);
    }
  }

  const { pushManager } = await navigator.serviceWorker.ready;
  let iscrizione = await pushManager.getSubscription();

  function mostra() {
    pulsante.textContent = iscrizione
      ? "Disattiva su questo dispositivo"
      : "Attiva su questo dispositivo";
    pulsante.hidden = false;
  }

  async function attiva() {
    // Il permesso si può chiedere solo dopo un tocco dell'utente
    if ((await Notification.requestPermission()) !== "granted") {
      stato.textContent = "Le notifiche sono bloccate: si riattivano dalle impostazioni del sito.";
      return;
    }
    const nuova = await pushManager.subscribe({
      userVisibleOnly: true,
      applicationServerKey: sezione.dataset.vapidKey
    });
    try {
      await manda("POST", nuova);
    } catch (errore) {
      // daylog non l'ha salvata: meglio nessuna iscrizione che una a cui non arriva niente
      await nuova.unsubscribe();
      throw errore;
    }
    iscrizione = nuova;
    stato.textContent = "Notifiche attive.";
  }

  async function disattiva() {
    await manda("DELETE", { endpoint: iscrizione.endpoint });
    await iscrizione.unsubscribe();
    iscrizione = null;
    stato.textContent = "Notifiche disattivate.";
  }

  pulsante.addEventListener("click", async () => {
    pulsante.disabled = true;
    stato.textContent = "";
    try {
      await (iscrizione ? disattiva() : attiva());
    } catch (errore) {
      console.error(errore);
      stato.textContent = "Non ha funzionato: ricarica la pagina e riprova.";
    }
    pulsante.disabled = false;
    mostra();
  });

  mostra();
})();
