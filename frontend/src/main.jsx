import { useEffect, useRef, useState } from 'react';
import { createRoot } from 'react-dom/client';
import { ArrowRight, CalendarDays, Clock3, MapPin, Ticket, TrainFront, X } from 'lucide-react';
import './styles.css';

const puneDate = () => new Date().toLocaleDateString('sv-SE', { timeZone: 'Asia/Kolkata' });

function getSession() {
  try {
    const existing = localStorage.getItem('metro-demo-session');
    if (existing) return existing;
    const session = crypto.randomUUID();
    localStorage.setItem('metro-demo-session', session);
    return session;
  } catch {
    return crypto.randomUUID();
  }
}

async function api(path, options = {}) {
  const response = await fetch(`/api${path}`, options);
  if (!response.headers.get('content-type')?.includes('application/json')) {
    throw Error('The booking service is unavailable. Please try again.');
  }
  const data = await response.json();
  if (!response.ok) throw Error(data.error || 'The booking service is unavailable.');
  return data;
}

function TicketDialog({ ticket, stationName, busy, notice, onClose, onCancel }) {
  const dialog = useRef(null);
  useEffect(() => {
    dialog.current.showModal();
  }, []);

  return <dialog ref={dialog} className="ticket-modal" onClose={onClose} aria-labelledby="ticket-title">
    <button type="button" className="close" aria-label="Close ticket" onClick={() => dialog.current.close()}><X size={18}/></button>
    <div className="ticket-top">
      <div className="brand-mark"><TrainFront size={20}/></div>
      <div><b id="ticket-title">Demo ticket</b><small>Simulated payment · {ticket.status === 'CANCELLED' ? 'Cancelled' : 'Confirmed'}</small></div>
    </div>
    <div className="ticket-stations">
      <div><small>FROM</small><b>{stationName(ticket.source)}</b></div><ArrowRight/>
      <div><small>TO</small><b>{stationName(ticket.destination)}</b></div>
    </div>
    <div className="ticket-details">
      <span>DATE <b>{ticket.travel_date}</b></span>
      <span>PASSENGERS <b>{ticket.passengers}</b></span>
      <span>FARE <b>₹{ticket.fare}</b></span>
    </div>
    <div className="ticket-code">{ticket.booking_code}</div>
    <p className="ticket-note">Unofficial demo. This ticket cannot be used for travel.</p>
    {notice && <p role="alert" className="notice error">{notice}</p>}
    {ticket.status === 'CONFIRMED' && <button type="button" className="cancel-button" disabled={busy} onClick={onCancel}>
      {busy ? 'Cancelling…' : 'Cancel demo ticket'}
    </button>}
  </dialog>;
}

function App() {
  const [session] = useState(getSession);
  const [stations, setStations] = useState([]);
  const [bookings, setBookings] = useState([]);
  const [form, setForm] = useState({source:'vanaz', destination:'civil-court', passengers:1, ticket_type:'one-way', travel_date:puneDate()});
  const [boot, setBoot] = useState(0);
  const [loadError, setLoadError] = useState('');
  const [quote, setQuote] = useState(null);
  const [quoteError, setQuoteError] = useState('');
  const [notice, setNotice] = useState(null);
  const [ticket, setTicket] = useState(null);
  const [ticketError, setTicketError] = useState('');
  const [busy, setBusy] = useState(false);
  const submitLock = useRef(false);
  const draft = useRef(null);
  const quoteKey = JSON.stringify(form);

  useEffect(() => {
    const controller = new AbortController();
    const options = { signal: controller.signal, headers: { 'X-Demo-Session': session } };
    setLoadError('');
    Promise.all([api('/stations', options), api('/bookings', options)]).then(([stationData, tickets]) => {
      if (controller.signal.aborted) return;
      setStations(stationData);
      setBookings(tickets);
    }).catch(error => {
      if (!controller.signal.aborted) setLoadError(error.message);
    });
    return () => controller.abort();
  }, [session, boot]);

  useEffect(() => {
    if (!stations.length) return;
    const controller = new AbortController();
    setQuoteError('');
    api('/fare', { method: 'POST', body: quoteKey, signal: controller.signal,
      headers: { 'Content-Type': 'application/json' } }).then(data => {
      if (!controller.signal.aborted) setQuote({key: quoteKey, fare: data.fare});
    }).catch(error => {
      if (!controller.signal.aborted) setQuoteError(error.message);
    });
    return () => controller.abort();
  }, [quoteKey, stations]);

  const fare = quote?.key === quoteKey ? quote.fare : null;
  const stationName = id => stations.find(station => station.id === id)?.name || id;
  const update = (key, value) => setForm(previous => ({...previous, [key]:value}));
  const headers = { 'X-Demo-Session': session };
  const remember = booking => setBookings(previous => [
    booking, ...previous.filter(item => item.booking_code !== booking.booking_code),
  ]);

  async function submit(event) {
    event.preventDefault();
    if (submitLock.current || fare === null) return;
    submitLock.current = true;
    setBusy(true);
    setNotice(null);
    if (draft.current?.form !== quoteKey) draft.current = { form: quoteKey, key: crypto.randomUUID() };
    try {
      const booked = await api('/bookings', { method:'POST', body:quoteKey, headers:{
        ...headers, 'Content-Type':'application/json', 'Idempotency-Key': draft.current.key,
      } });
      draft.current = null;
      remember(booked);
      setTicketError('');
      setTicket(booked);
      setNotice({type:'success', text:`Demo ticket ${booked.booking_code} confirmed`});
    } catch (error) {
      setNotice({type:'error', text:error.message});
    } finally {
      submitLock.current = false;
      setBusy(false);
    }
  }

  async function openTicket(code) {
    setNotice(null);
    setTicketError('');
    try {
      setTicket(await api(`/bookings/${code}`, { headers }));
    } catch (error) {
      setNotice({type:'error', text:error.message});
    }
  }

  async function cancel() {
    setBusy(true);
    setTicketError('');
    try {
      const updated = await api(`/bookings/${ticket.booking_code}/cancel`, { method:'POST', headers });
      remember(updated);
      setTicket(current => current?.booking_code === updated.booking_code ? updated : current);
    } catch (error) {
      setTicketError(error.message);
    } finally {
      setBusy(false);
    }
  }

  return <div className="app-shell">
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark"><TrainFront size={22}/></div><div><strong>Metro<span>Pulse</span></strong><small>UNOFFICIAL DEMO</small></div></div>
      <nav><a href="#book" className="active"><Ticket size={18}/> Book ticket</a><a href="#journeys"><Clock3 size={18}/> My journeys</a></nav>
    </aside>
    <main className="main">
      <header><h1>Pune Metro booking</h1><a className="mobile-journeys" href="#journeys">My journeys</a></header>
      <section className="hero">
        <div><p className="eyebrow light">UNOFFICIAL DEMO</p><h2>Plan your Pune<br/><em>metro journey.</em></h2>
          <p className="hero-copy">Explore a sample route with simulated fares and payments.</p></div>
        <div className="hero-art" aria-hidden="true"><div className="sun"/><div className="track"/><div className="train"><span/><span/><span/></div><div className="city city-one"/><div className="city city-two"/></div>
      </section>
      {loadError && <div className="notice error" role="alert">{loadError}<button type="button" onClick={() => setBoot(boot + 1)}>Retry</button></div>}
      {notice && <p className={`notice ${notice.type}`} role={notice.type === 'error' ? 'alert' : 'status'}>{notice.text}</p>}
      <section className="content-grid" id="book">
        <div className="booking-card">
          <div className="card-heading"><h3>Where are you headed?</h3></div>
          <form onSubmit={submit}>
            <div className="route-fields">
              <label><span>From</span><div className="select-wrap"><MapPin size={17}/><select aria-label="From" required value={form.source} onChange={e=>update('source',e.target.value)}>{stations.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></div></label>
              <button type="button" className="swap" aria-label="Swap stations" onClick={()=>setForm(previous=>({...previous,source:previous.destination,destination:previous.source}))}><ArrowRight size={17}/></button>
              <label><span>To</span><div className="select-wrap"><MapPin size={17}/><select aria-label="To" required value={form.destination} onChange={e=>update('destination',e.target.value)}>{stations.map(s=><option key={s.id} value={s.id}>{s.name}</option>)}</select></div></label>
            </div>
            <div className="form-row">
              <label><span>Travel date</span><div className="input-wrap"><CalendarDays size={17}/><input required type="date" min={puneDate()} value={form.travel_date} onChange={e=>update('travel_date',e.target.value)}/></div></label>
              <label><span>Passengers</span><div className="input-wrap"><Ticket size={17}/><select aria-label="Passengers" value={form.passengers} onChange={e=>update('passengers',Number(e.target.value))}>{[1,2,3,4,5,6,7,8].map(n=><option key={n} value={n}>{n} passenger{n>1?'s':''}</option>)}</select></div></label>
            </div>
            <div className="ticket-toggle"><span>Ticket type</span><div>
              {[['one-way','One way'],['return','Return']].map(([key,label]) => <button key={key} type="button" className={form.ticket_type===key?'selected':''} aria-pressed={form.ticket_type===key} onClick={()=>update('ticket_type',key)}>{label}</button>)}
            </div></div>
            {quoteError && <p className="notice error" role="alert">{quoteError}</p>}
            <div className="fare-line">
              <div aria-live="polite"><small>DEMO FARE</small><strong>{fare === null ? '—' : `₹${fare}`}</strong></div>
              <button className="primary" type="submit" disabled={busy || fare === null}>{busy ? 'Booking…' : 'Book demo ticket'} <ArrowRight size={18}/></button>
            </div>
          </form>
        </div>
        <div className="map-card">
          <div className="card-heading"><h3>Sample route</h3></div>
          <div className="metro-map" aria-hidden="true"><div className="line aqua"><span/><span/><span/><span/><span/></div><div className="line purple"><span/><span/><span/><span/></div><div className="map-labels"><b>Vanaz</b><b>Civil Court</b><b>Ramwadi</b></div></div>
          <p className="demo-copy">Bookings are stored for this browser’s demo session. No payment information is collected.</p>
        </div>
      </section>
      <section className="recent" id="journeys">
        <div className="section-title"><h3>My demo journeys</h3></div>
        {bookings.length===0 ? <div className="empty">Your demo tickets will appear here.</div> :
          <div className="journeys">{bookings.map(booking=><div className="journey" key={booking.booking_code}>
            <div className="journey-icon"><TrainFront size={18}/></div>
            <div className="journey-route"><b>{stationName(booking.source)} <ArrowRight size={13}/> {stationName(booking.destination)}</b><small>{booking.travel_date} · {booking.ticket_type==='return'?'Return':'One way'} · {booking.passengers} passenger{booking.passengers>1?'s':''}</small></div>
            <strong>₹{booking.fare}</strong>
            <span className={booking.status === 'CANCELLED' ? 'cancelled' : 'confirmed'}>{booking.status === 'CANCELLED' ? 'Cancelled' : 'Confirmed'}</span>
            <button type="button" className="view-button" onClick={()=>openTicket(booking.booking_code)}>View ticket</button>
          </div>)}</div>}
      </section>
    </main>
    {ticket && <TicketDialog ticket={ticket} stationName={stationName} busy={busy} notice={ticketError}
      onClose={()=>setTicket(null)} onCancel={cancel}/>}
  </div>;
}

createRoot(document.getElementById('root')).render(<App/>);
