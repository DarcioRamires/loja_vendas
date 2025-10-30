
// Simple client-side store simulation for GitHub Pages
const Store = (function(){
  const productsURL = 'data/products.json';
  function fetchProducts(){ return fetch(productsURL).then(r=>r.json()).catch(()=>[]); }
  function getCart(){ return JSON.parse(localStorage.getItem('store_cart')||'[]'); }
  function saveCart(c){ localStorage.setItem('store_cart', JSON.stringify(c)); }
  function addToCart(id){ const p = window._products.find(x=>x.id==id); if(!p) return; const c=getCart(); const item=c.find(i=>i.id==id); if(item) item.qty++; else c.push({id:id, qty:1}); saveCart(c); renderCart(); }
  function removeFromCart(id){ let c = getCart().filter(i=>i.id!=id); saveCart(c); renderCart(); }
  function renderProducts(targetId='product-list'){
    fetchProducts().then(products=>{
      window._products = products;
      const el = document.getElementById(targetId);
      if(!el) return;
      el.innerHTML = products.map(p=>`
        <div class="product" data-id="${p.id}">
          <h3>${p.title}</h3>
          <p>${p.description||''}</p>
          <p><strong>R$ ${p.price.toFixed(2)}</strong></p>
          <button onclick="Store.addToCart(${p.id})">Adicionar ao carrinho</button>
        </div>
      `).join('');
    });
  }
  function renderCart(targetId='cart'){
    const el = document.getElementById(targetId);
    if(!el) return;
    const cart = getCart();
    if(cart.length===0){ el.innerHTML = '<p>Carrinho vazio</p>'; return; }
    const lines = cart.map(ci=>{
      const p = window._products?.find(x=>x.id==ci.id) || {title:'Produto', price:0};
      return `<div>${p.title} — ${ci.qty} x R$ ${p.price.toFixed(2)} <button onclick="Store.removeFromCart(${ci.id})">Remover</button></div>`;
    });
    el.innerHTML = lines.join('') + `<hr/><div>Total: R$ ${cart.reduce((s,ci)=>{ const p=window._products?.find(x=>x.id==ci.id)||{price:0}; return s + (p.price*ci.qty); },0).toFixed(2)}</div>`;
  }
  // Simple auth simulation
  function login(username){ localStorage.setItem('store_user', username); renderAuth(); }
  function logout(){ localStorage.removeItem('store_user'); renderAuth(); }
  function getUser(){ return localStorage.getItem('store_user'); }
  function renderAuth(targetId='auth-status'){
    const el = document.getElementById(targetId);
    if(!el) return;
    const u = getUser();
    if(u) el.innerHTML = `Olá, ${u} — <a href="#" onclick="Store.logout()">Sair</a>`;
    else el.innerHTML = `<form onsubmit="event.preventDefault(); Store.login(this.username.value); this.reset();"><input name="username" placeholder="Usuário" required/> <button type="submit">Entrar</button></form>`;
  }
  return { fetchProducts, renderProducts, renderCart, addToCart, removeFromCart, login, logout, getUser, renderAuth };
})();

// Expose to window for inline handlers
window.Store = Store;

// Auto-initialize on DOMContentLoaded
document.addEventListener('DOMContentLoaded', ()=>{
  Store.renderProducts();
  Store.renderCart();
  Store.renderAuth();
});
