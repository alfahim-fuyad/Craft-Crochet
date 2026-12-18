/* Crochet with Ema — main JS. Lightweight, no external deps. */
(function () {
  "use strict";

  // Dark mode toggle (persisted in localStorage) — syncs Bootstrap components too
  function initTheme() {
    var saved = localStorage.getItem("cc-theme");
    if (saved === "dark") {
      document.documentElement.setAttribute("data-theme", "dark");
      document.documentElement.setAttribute("data-bs-theme", "dark");
    }
    var btn = document.querySelector(".theme-toggle");
    if (!btn) return;
    btn.addEventListener("click", function () {
      var cur = document.documentElement.getAttribute("data-theme");
      if (cur === "dark") {
        document.documentElement.removeAttribute("data-theme");
        document.documentElement.removeAttribute("data-bs-theme");
        localStorage.setItem("cc-theme", "light");
      } else {
        document.documentElement.setAttribute("data-theme", "dark");
        document.documentElement.setAttribute("data-bs-theme", "dark");
        localStorage.setItem("cc-theme", "dark");
      }
    });
  }

  // Announcement bar dismiss (persisted for the session)
  function initAnnouncement() {
    var bar = document.getElementById("announcementBar");
    if (!bar) return;
    if (sessionStorage.getItem("cc-announcement-dismissed") === "1") {
      bar.classList.add("is-hidden");
      return;
    }
    var btn = bar.querySelector("[data-dismiss-announcement]");
    if (!btn) return;
    btn.addEventListener("click", function () {
      bar.classList.add("is-hidden");
      sessionStorage.setItem("cc-announcement-dismissed", "1");
    });
  }

  // Hero slider (arrows, dots, auto-advance)
  function initHeroSlider() {
    var slider = document.querySelector("[data-hero-slider]");
    if (!slider) return;
    var slides = slider.querySelectorAll(".hero-slide");
    var dots = slider.querySelectorAll(".hero-dot");
    var index = 0;
    var timer = null;
    var AUTO_MS = 6500;

    function show(i) {
      index = (i + slides.length) % slides.length;
      slides.forEach(function (s, n) { s.classList.toggle("is-active", n === index); });
      dots.forEach(function (d, n) { d.classList.toggle("is-active", n === index); });
    }
    function play() {
      stop();
      timer = setInterval(function () { show(index + 1); }, AUTO_MS);
    }
    function stop() { if (timer) { clearInterval(timer); timer = null; } }

    var prev = slider.querySelector("[data-hero-prev]");
    var next = slider.querySelector("[data-hero-next]");
    if (prev) prev.addEventListener("click", function () { show(index - 1); play(); });
    if (next) next.addEventListener("click", function () { show(index + 1); play(); });
    dots.forEach(function (d) {
      d.addEventListener("click", function () { show(parseInt(d.getAttribute("data-hero-dot"), 10)); play(); });
    });
    slider.addEventListener("mouseenter", stop);
    slider.addEventListener("mouseleave", play);
    play();
  }

  // Search suggestions (AJAX, debounced)
  function initSearch() {
    var input = document.querySelector("[data-search-input]");
    var box = document.querySelector("[data-search-suggestions]");
    if (!input || !box) return;
    var timer = null;
    function currentCategory() {
      var sel = document.querySelector("[data-search-category]");
      return sel ? sel.value : "";
    }
    input.addEventListener("input", function () {
      clearTimeout(timer);
      var q = input.value.trim();
      if (q.length < 2) { box.classList.remove("is-visible"); return; }
      timer = setTimeout(function () {
        var url = "/shop/search-suggestions/?q=" + encodeURIComponent(q);
        var cat = currentCategory();
        if (cat) url += "&category=" + encodeURIComponent(cat);
        fetch(url, {
          headers: { "X-Requested-With": "XMLHttpRequest" }
        })
          .then(function (r) { return r.json(); })
          .then(function (data) {
            box.innerHTML = "";
            if (!data.results || !data.results.length) {
              box.classList.remove("is-visible");
              return;
            }
            data.results.forEach(function (p) {
              var a = document.createElement("a");
              a.href = p.url;
              a.innerHTML = "<span>" + escapeHtml(p.name) + "</span><strong>৳" + p.price + "</strong>";
              box.appendChild(a);
            });
            box.classList.add("is-visible");
          })
          .catch(function () { box.classList.remove("is-visible"); });
      }, 250);
    });
    document.addEventListener("click", function (e) {
      if (!input.contains(e.target) && !box.contains(e.target)) {
        box.classList.remove("is-visible");
      }
    });
  }

  // Header search — custom category dropdown (styled menu over a hidden real select)
  function initCategoryDropdown() {
    var box = document.querySelector("[data-cat-dropdown]");
    if (!box) return;
    var btn = box.querySelector("[data-cat-btn]");
    var menu = box.querySelector("[data-cat-menu]");
    var label = box.querySelector("[data-cat-label]");
    var select = box.querySelector("[data-search-category]");
    if (!btn || !menu) return;

    function close() {
      box.classList.remove("is-open");
      btn.setAttribute("aria-expanded", "false");
    }
    btn.addEventListener("click", function (e) {
      e.stopPropagation();
      var open = box.classList.toggle("is-open");
      btn.setAttribute("aria-expanded", open ? "true" : "false");
      if (open) {
        var active = menu.querySelector(".search-cat-option.is-active");
        if (active) active.scrollIntoView({ block: "nearest" });
      }
    });
    menu.querySelectorAll("[data-cat-option]").forEach(function (opt) {
      opt.addEventListener("click", function () {
        menu.querySelectorAll("[data-cat-option]").forEach(function (o) {
          o.classList.remove("is-active");
          o.setAttribute("aria-selected", "false");
        });
        opt.classList.add("is-active");
        opt.setAttribute("aria-selected", "true");
        if (select) select.value = opt.value;
        if (label) {
          var name = opt.querySelector(".search-cat-name");
          label.textContent = opt.value && name ? name.textContent : "Select Category";
        }
        close();
        // Live-refresh suggestions with the chosen category
        var input = document.querySelector("[data-search-input]");
        if (input && input.value.trim().length >= 2) {
          input.dispatchEvent(new Event("input", { bubbles: true }));
        }
      });
    });
    document.addEventListener("click", function (e) {
      if (e.target && !e.target.isConnected) return;
      if (!box.contains(e.target)) close();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape") close();
    });
  }

  // Product image gallery (thumbnail switch)
  function initGallery() {
    var thumbs = document.querySelectorAll(".product-thumbnail");
    var main = document.querySelector(".product-main-image img");
    if (!thumbs.length || !main) return;
    thumbs.forEach(function (t) {
      t.addEventListener("click", function () {
        // Thumbs are tiny previews (smart_img:200); swapping the thumb's own
        // src into the big main slot made real photos blurry. data-full holds
        // the full-size (1600px) URL set by the template — only loaded on click.
        var img = t.querySelector("img");
        main.src = img.getAttribute("data-full") || img.src;
        thumbs.forEach(function (x) { x.classList.remove("active"); });
        t.classList.add("active");
      });
    });
  }

  // Quantity selector
  function initQty() {
    document.querySelectorAll("[data-qty]").forEach(function (wrap) {
      var input = wrap.querySelector("input");
      var dec = wrap.querySelector("[data-qty-dec]");
      var inc = wrap.querySelector("[data-qty-inc]");
      if (!input) return;
      if (dec) dec.addEventListener("click", function () {
        var v = parseInt(input.value) || 1;
        if (v > 1) input.value = v - 1;
      });
      if (inc) inc.addEventListener("click", function () {
        var max = parseInt(input.getAttribute("max")) || 99;
        var v = parseInt(input.value) || 1;
        if (v < max) input.value = v + 1;
      });
    });
  }

  // Variation selector
  function initVariations() {
    document.querySelectorAll("[data-variation-group]").forEach(function (group) {
      var hidden = group.querySelector("input[type=hidden]");
      group.querySelectorAll(".variation-option").forEach(function (opt) {
        opt.addEventListener("click", function () {
          group.querySelectorAll(".variation-option").forEach(function (x) { x.classList.remove("active"); });
          opt.classList.add("active");
          if (hidden) hidden.value = opt.getAttribute("data-value");
        });
      });
    });
  }

  // Auto-dismiss alerts after 5s
  function initAlerts() {
    document.querySelectorAll(".alert:not(.alert-persistent)").forEach(function (el) {
      setTimeout(function () {
        if (el.parentNode) el.parentNode.removeChild(el);
      }, 5000);
    });
  }

  function escapeHtml(s) {
    return s.replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  // Rotating announcement messages
  function initAnnouncementRotator() {
    var rotator = document.querySelector("[data-announcement-rotator]");
    if (!rotator) return;
    var msgs = rotator.querySelectorAll(".announcement-msg");
    if (msgs.length < 2) return;
    var index = 0;
    setInterval(function () {
      msgs[index].classList.remove("is-active");
      index = (index + 1) % msgs.length;
      msgs[index].classList.add("is-active");
    }, 3800);
  }

  // Floating chat widget (lightweight rule-based assistant)
  function initChatWidget() {
    var widget = document.querySelector("[data-chat-widget]");
    if (!widget) return;
    var body = widget.querySelector("[data-chat-body]");
    var form = widget.querySelector("[data-chat-form]");
    var input = widget.querySelector("[data-chat-input]");
    if (!body || !form || !input) return;

    var phone = widget.getAttribute("data-phone") || "";
    var freeShip = widget.getAttribute("data-free-ship") || "1000";
    var quickBox = body.querySelector("[data-chat-quick]");
    var CHAT_I18N = (window.CC.i18n && window.CC.i18n.chat) || {};
    var QUICK = {
      shipping: (CHAT_I18N.quick && CHAT_I18N.quick.shipping) || "Shipping Info",
      track: (CHAT_I18N.quick && CHAT_I18N.quick.track) || "Track My Order",
      cod: (CHAT_I18N.quick && CHAT_I18N.quick.cod) || "Cash on Delivery",
      human: (CHAT_I18N.quick && CHAT_I18N.quick.human) || "Talk to a Human",
      offers: (CHAT_I18N.quick && CHAT_I18N.quick.offers) || "Offers & Discounts",
      returns: (CHAT_I18N.quick && CHAT_I18N.quick.returns) || "Return Policy",
      products: (CHAT_I18N.quick && CHAT_I18N.quick.products) || "Handmade Products"
    };
    // Same icons as the static template chips — JS-rendered chips must not lose them.
    var QUICK_EMOJI = { shipping: "🚚", track: "📦", cod: "💵", human: "💬", offers: "🎁", returns: "🔄", products: "🧶" };
    function quickLabel(key) {
      return (QUICK_EMOJI[key] ? QUICK_EMOJI[key] + " " : "") + QUICK[key];
    }

    // Keyword rules — first match wins, word-boundary aware. Answers come
    // from the page-rendered CC.i18n.chat.answers (current language).
    var RULES = [
      // COD/payment first: "cash on delivery / ডেলিভারি" contains "delivery",
      // so without the earlier position it wrongly hit the shipping rule.
      { k: ["cod", "cash on delivery", "payment", "pay", "bkash", "nagad", "card", "taka den", "পেমেন্ট", "টাকা", "ক্যাশ অন ডেলিভারি"], a: "cod" },
      { k: ["shipping", "shipment", "deliver", "delivery", "courier", "charge", "pathabo", "pathate", "how many days", "koto din", "কত দিন", "কতদিন", "ডেলিভারি", "শিপিং", "পাঠাব"], a: "shipping" },
      { k: ["cancel", "cancellation", "বাতিল"], a: "human" },
      { k: ["track", "order status", "where is my order", "my order", "order number", "order kothay", "ট্র্যাক", "অর্ডার"], a: "track" },
      { k: ["return", "refund", "exchange", "replace", "damaged", "faulty", "broke", "রিটার্ন", "ফেরত"], a: "returns" },
      { k: ["offer", "discount", "coupon", "promo", "sale", "code", "cheap", "price", "dam", "দাম", "dam koto", "অফার", "ছাড়"], a: "offers" },
      { k: ["handmade", "custom", "bulk", "wholesale", "crochet", "handmade kori", "হ্যান্ডমেড", "কাস্টম"], a: "products" },
      { k: ["product", "flower", "bag", "toy", "earring", "coaster", "scarf", "hat", "bouquet", "stock", "available", "স্টক", "প্রোডাক্ট", "ফুল", "ব্যাগ", "খেলনা"], a: "products" },
      { k: ["human", "agent", "call", "phone", "contact", "talk", "whatsapp", "messenger", "location", "where are you", "ঠিকানা", "কথা", "ফোন"], a: "human" },
      { k: ["hi", "hello", "salam", "assalamu", "hey", "hii", "hello there", "good morning", "good evening", "হ্যালো", "আসসালাম"], a: "greet" },
      { k: ["thanks", "thank you", "thnx", "tnx", "dhonnobad", "ধন্যবাদ"], a: "thanks" }
    ];

    function escapeRegex(s) { return s.replace(/[.*+?^${}()|[\]\\]/g, "\\$&"); }
    // \b in JS regex is ASCII-only: Bengali characters are never \w, so with
    // \b those keywords could never match and every Bangla question fell
    // through to the generic fallback. ASCII words keep word boundaries;
    // Bangla words match as plain substrings (distinctive enough here).
    function isAsciiWord(s) { return /^[A-Za-z0-9_]+$/.test(s); }
    var MATCHERS = RULES.map(function (rule) {
      // "order number"-style phrases match anywhere; single ASCII words need
      // word boundaries; Bangla single words must NOT have \b.
      var words = rule.k.filter(function (k) { return k.indexOf(" ") === -1; });
      var phrases = rule.k.filter(function (k) { return k.indexOf(" ") !== -1; });
      var asciiWords = words.filter(isAsciiWord);
      var uniWords = words.filter(function (k) { return !isAsciiWord(k); });
      var parts = [];
      if (asciiWords.length) parts.push("\\b(" + asciiWords.map(escapeRegex).join("|") + ")");
      if (uniWords.length) parts.push("(" + uniWords.map(escapeRegex).join("|") + ")");
      if (phrases.length) parts.push(phrases.map(escapeRegex).join("|"));
      return parts.length ? new RegExp(parts.join("|"), "i") : null;
    });

    function answerFor(text) {
      var answers = CHAT_I18N.answers || {};
      for (var i = 0; i < MATCHERS.length; i++) {
        if (MATCHERS[i] && MATCHERS[i].test(text)) return answers[RULES[i].a] || null;
      }
      return null;
    }

    function scrollBottom() { body.scrollTop = body.scrollHeight; }

    function persist() {
      try {
        var msgs = body.querySelectorAll(".chat-row:not(.chat-typing):not([data-chat-welcome]) .chat-bubble-text");
        var arr = [];
        msgs.forEach(function (m) {
          arr.push({ who: m.parentNode.classList.contains("chat-row-user") ? "user" : "bot", t: m.textContent });
        });
        sessionStorage.setItem("cc-chat", JSON.stringify(arr));
      } catch (e) {}
    }

    function addRow(text, who) {
      var row = document.createElement("div");
      row.className = "chat-row chat-row-" + who;
      var bubble = document.createElement("div");
      bubble.className = "chat-bubble-text";
      bubble.textContent = text;
      row.appendChild(bubble);
      body.insertBefore(row, quickBox);
      persist();
    }

    function botReply(userText) {
      var answer = answerFor((userText || "").toLowerCase()) ||
        ((CHAT_I18N.answers && CHAT_I18N.answers.fallback) ||
        "Thanks for your message! 💚 For anything specific our team is one tap away — " +
        "\"Continue on Messenger\" below or call " + phone +
        ".\nMeanwhile you can ask me about shipping, orders, payments or products.");

      // Typing indicator
      var typing = document.createElement("div");
      typing.className = "chat-row chat-row-bot chat-typing";
      typing.innerHTML = '<div class="chat-bubble-text"><span class="chat-dot"></span><span class="chat-dot"></span><span class="chat-dot"></span></div>';
      body.insertBefore(typing, quickBox);
      scrollBottom();

      setTimeout(function () {
        if (typing.parentNode) typing.parentNode.removeChild(typing);
        addRow(answer, "bot");
        scrollBottom();
      }, 850);
    }

    function showQuick() {
      if (!quickBox) return;
      quickBox.innerHTML = "";
      Object.keys(QUICK).forEach(function (key) {
        var b = document.createElement("button");
        b.type = "button";
        b.textContent = quickLabel(key);
        b.addEventListener("click", function (e) {
          // The handler empties quickBox (removing this button from the DOM)
          // mid-click — stop propagation so the outside-click closer never sees
          // a detached target and slams the panel shut.
          e.stopPropagation();
          addRow(quickLabel(key), "user");
          quickBox.innerHTML = "";
          botReply(key);
        });
        quickBox.appendChild(b);
      });
    }

    function clearConversation() {
      // Remove everything except the welcome bubble, then restore quick replies
      body.querySelectorAll(".chat-row:not([data-chat-welcome])").forEach(function (r) { r.remove(); });
      try { sessionStorage.removeItem("cc-chat"); } catch (e) {}
      showQuick();
      var welcome = body.querySelector("[data-chat-welcome]");
      if (welcome) welcome.style.display = "";
      scrollBottom();
    }

    function restoreConversation() {
      var saved;
      try { saved = JSON.parse(sessionStorage.getItem("cc-chat") || "null"); } catch (e) {}
      if (!saved || !saved.length) return;
      var welcome = body.querySelector("[data-chat-welcome]");
      if (welcome) welcome.style.display = "none";
      saved.forEach(function (m) {
        var row = document.createElement("div");
        row.className = "chat-row chat-row-" + (m.who === "user" ? "user" : "bot");
        var bubble = document.createElement("div");
        bubble.className = "chat-bubble-text";
        bubble.textContent = m.t;
        row.appendChild(bubble);
        body.insertBefore(row, quickBox);
      });
      if (quickBox) quickBox.innerHTML = "";
      scrollBottom();
    }

    function openPanel() {
      widget.classList.add("is-open");
      widget.classList.remove("is-dismissed");
      setTimeout(function () { input.focus(); scrollBottom(); }, 250);
    }
    function closePanel() { widget.classList.remove("is-open"); }

    widget.querySelectorAll("[data-chat-toggle]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        if (widget.classList.contains("is-open")) closePanel();
        else openPanel();
      });
    });
    var clearBtn = widget.querySelector("[data-chat-clear]");
    if (clearBtn) clearBtn.addEventListener("click", clearConversation);
    document.addEventListener("click", function (e) {
      // Skip detached targets (a node removed from the DOM mid-click-bubble,
      // e.g. quick-reply buttons) — they report contains() as false.
      if (e.target && !e.target.isConnected) return;
      if (widget.classList.contains("is-open") && !widget.contains(e.target)) closePanel();
    });
    document.addEventListener("keydown", function (e) {
      if (e.key === "Escape" && widget.classList.contains("is-open")) closePanel();
    });

    form.addEventListener("submit", function (e) {
      e.preventDefault();
      var text = input.value.trim();
      if (!text) return;
      addRow(text, "user");
      input.value = "";
      if (quickBox) quickBox.innerHTML = "";
      botReply(text);
    });

    restoreConversation();
    // Always rebind quick replies with fresh JS-created buttons — the static
    // template buttons ship without listeners, so they must be replaced.
    if (!body.querySelector(".chat-row-user")) showQuick();
  }

  // Show/hide password toggles — one delegated listener covers every
  // .password-wrap on the page (login, signup, change/reset password).
  function initPasswordToggle() {
    document.addEventListener("click", function (e) {
      var btn = e.target.closest(".password-toggle");
      if (!btn) return;
      var wrap = btn.closest(".password-wrap");
      var input = wrap && wrap.querySelector("input");
      if (!input) return;
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      btn.setAttribute("aria-pressed", show ? "true" : "false");
      btn.innerHTML = '<i data-lucide="' + (show ? "eye-off" : "eye") + '"></i>';
      if (window.lucide) window.lucide.createIcons();
    });
  }

  // ===== Toast notifications — smooth, icon-labeled, auto-dismiss (3s) =====
  // Used by Django flash messages (base.html) AND the AJAX cart/wishlist flows.
  var TOAST_ICONS = {
    success: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>',
    error: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M15 9l-6 6M9 9l6 6"/></svg>',
    info: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="12" cy="12" r="9"/><path d="M12 8h.01M12 12v4"/></svg>',
    warning: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0z"/><path d="M12 9v4M12 17h.01"/></svg>',
    heart: '<svg viewBox="0 0 24 24" fill="currentColor" stroke="none"><path d="M12 21.35C6.5 17.36 3 14.1 3 10.6 3 8 5.2 6 7.7 6c1.7 0 3.3.9 4.3 2.4C13 6.9 14.6 6 16.3 6 18.8 6 21 8 21 10.6c0 3.5-3.5 6.76-9 10.75z"/></svg>',
    cart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><circle cx="9" cy="21" r="1.5"/><circle cx="19" cy="21" r="1.5"/><path d="M2 3h3l2.6 12.6A2 2 0 0 0 9.6 17h8.8a2 2 0 0 0 2-1.6L22 7H6"/></svg>'
  };
  var toastWrap = null;
  function getToastWrap() {
    if (!toastWrap) {
      toastWrap = document.createElement("div");
      toastWrap.className = "cc-toast-wrap";
      document.body.appendChild(toastWrap);
    }
    return toastWrap;
  }

  window.CC = window.CC || {};
  /* CC.t(str) — translate a server-returned message (or any string) into the
     current storefront language using the map + regex patterns from the page. */
  window.CC.t = function (str) {
    var i18n = window.CC.i18n || {};
    if (!str || i18n.lang !== "bn") return str;
    if (i18n.toastMap && i18n.toastMap[str]) return i18n.toastMap[str];
    (i18n.toastPatterns || []).forEach(function (p) {
      str = str.replace(new RegExp(p[0]), p[1]);
    });
    return str;
  };
  /**
   * CC.toast({ message, type, duration }) — type: success|error|info|warning|heart|cart
   * duration defaults to 3000ms to match the flash-message UX.
   */
  window.CC.toast = function (opts) {
    var o = typeof opts === "string" ? { message: opts } : (opts || {});
    var type = TOAST_ICONS[o.type] ? o.type : "info";
    var el = document.createElement("div");
    el.className = "cc-toast cc-toast-" + type;
    el.setAttribute("role", "status");
    el.setAttribute("aria-live", "polite");
    el.innerHTML = '<span class="cc-toast-icon">' + (TOAST_ICONS[type] || TOAST_ICONS.info) + "</span>"
      + "<span>" + escapeHtml(o.message || "") + "</span>";
    getToastWrap().appendChild(el);
    var ttl = o.duration || 3000;
    setTimeout(function () { el.classList.add("is-out"); }, ttl);
    el.addEventListener("transitionend", function (e) {
      if (el.classList.contains("is-out") && e.propertyName === "opacity") el.remove();
    });
    setTimeout(function () { if (el.isConnected) el.remove(); }, ttl + 800); // safety net
  };

  // ===== AJAX cart / wishlist — no page reloads, live badges, 3s toasts =====
  function updateCartHud(count, total) {
    if (count !== null && count !== undefined) {
      document.querySelectorAll("[data-cart-count]").forEach(function (b) {
        b.textContent = count;
        b.hidden = !count;
      });
    }
    if (total !== null && total !== undefined) {
      document.querySelectorAll("[data-cart-total]").forEach(function (t) {
        t.textContent = "৳" + Number(total).toFixed(2);
      });
    }
  }
  function updateWishlistHud(count) {
    document.querySelectorAll("[data-wishlist-count]").forEach(function (b) {
      b.textContent = count;
      b.hidden = !count;
    });
  }
  function setHeartState(productId, active) {
    var i18n = window.CC.i18n || {};
    document.querySelectorAll('[data-wishlist-toggle="' + productId + '"]').forEach(function (btn) {
      btn.classList.toggle("is-active", active);
      var label = btn.querySelector("[data-wishlist-label]");
      if (label) label.textContent = active ? (i18n.inWishlist || "In Your Wishlist") : (i18n.addWishlist || "Add to Wishlist");
    });
  }
  function postAjax(form) {
    return fetch(form.action, {
      method: "POST",
      body: new FormData(form),
      headers: { "X-Requested-With": "XMLHttpRequest" },
      credentials: "same-origin"
    }).then(function (r) { return r.json(); });
  }

  document.addEventListener("submit", function (e) {
    var form = e.target;
    if (!(form instanceof HTMLFormElement)) return;

    // --- Add to cart ---
    if (form.hasAttribute("data-cart-form")) {
      e.preventDefault();
      var btn = form.querySelector('button[type="submit"]');
      if (btn) btn.disabled = true;
      postAjax(form).then(function (data) {
        if (data && data.ok) {
          updateCartHud(data.count, data.total);
          CC.toast({ message: CC.t(data.message) || CC.i18n.addedToCart, type: "cart" });
        } else {
          CC.toast({ message: CC.t((data && data.message)) || CC.i18n.notAdded, type: "error" });
        }
      }).catch(function () {
        form.submit(); // network hiccup → classic POST still works
      }).finally(function () { if (btn) btn.disabled = false; });
      return;
    }

    // --- Wishlist toggle (add) ---
    if (form.hasAttribute("data-wishlist-form")) {
      e.preventDefault();
      var productId = (form.querySelector("[data-wishlist-toggle]") || {}).value || null;
      postAjax(form).then(function (data) {
        if (data && data.ok) {
          updateWishlistHud(data.count);
          if (productId) setHeartState(productId, data.added);
          CC.toast({ message: CC.t(data.message) || CC.i18n.addedWishlist, type: "heart" });
        }
      }).catch(function () {
        form.submit();
      });
      return;
    }

    // --- Wishlist remove (wishlist page) ---
    if (form.hasAttribute("data-wishlist-remove")) {
      e.preventDefault();
      var box = form.closest("[data-wishlist-item]");
      postAjax(form).then(function (data) {
        if (data && data.ok) {
          updateWishlistHud(data.count);
          if (box) {
            box.style.transition = "opacity .3s ease, transform .3s ease";
            box.style.opacity = "0";
            box.style.transform = "scale(.96)";
            setTimeout(function () {
              box.remove();
              if (!document.querySelector("[data-wishlist-item]")) window.location.reload();
            }, 320);
          }
          CC.toast({ message: CC.t(data.message) || CC.i18n.removedWishlist, type: "success" });
        }
      }).catch(function () {
        form.submit();
      });
    }
  });

  // ===== Review form: live star value =====
  function initStarPicker() {
    document.querySelectorAll(".star-picker").forEach(function (picker) {
      var out = picker.querySelector("[data-star-value]");
      if (!out) return;
      function sync() {
        var checked = picker.querySelector("input:checked");
        out.textContent = checked ? checked.value + "/5" : "";
      }
      picker.addEventListener("change", sync);
      sync();
    });
  }
  document.addEventListener("DOMContentLoaded", initStarPicker);

  document.addEventListener("DOMContentLoaded", function () {
    initTheme();
    initAnnouncement();
    initAnnouncementRotator();
    initHeroSlider();
    initSearch();
    initCategoryDropdown();
    initGallery();
    initQty();
    initVariations();
    initAlerts();
    initChatWidget();
    initPasswordToggle();
    if (window.lucide) window.lucide.createIcons();
  });
})();
