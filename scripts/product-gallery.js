(function () {
  "use strict";

  function initProductGallery(gallery) {
    if (!gallery || gallery.dataset.pgInit === "1") return;
    gallery.dataset.pgInit = "1";

    var track = gallery.querySelector(".pg-track");
    var slides = track ? Array.prototype.slice.call(track.querySelectorAll(".pg-slide")) : [];
    if (!track || slides.length <= 1) return;

    var prevBtn = gallery.querySelector(".pg-prev");
    var nextBtn = gallery.querySelector(".pg-next");
    var counterCur = gallery.querySelector(".pg-counter-cur");
    var thumbs = Array.prototype.slice.call(gallery.querySelectorAll(".pg-thumb"));
    var total = slides.length;
    var currentIdx = 0;
    var rafPending = false;

    function syncUI(idx) {
      currentIdx = Math.max(0, Math.min(total - 1, idx));
      if (counterCur) counterCur.textContent = String(currentIdx + 1);
      if (prevBtn) prevBtn.disabled = currentIdx === 0;
      if (nextBtn) nextBtn.disabled = currentIdx === total - 1;

      thumbs.forEach(function (thumb, i) {
        var active = i === currentIdx;
        thumb.classList.toggle("is-active", active);
        thumb.setAttribute("aria-selected", active ? "true" : "false");
        if (active && typeof thumb.scrollIntoView === "function") {
          try {
            thumb.scrollIntoView({ behavior: "smooth", block: "nearest", inline: "center" });
          } catch (e) {
            // Fallback for older browsers
          }
        }
      });
    }

    function goToSlide(idx, instant) {
      var target = Math.max(0, Math.min(total - 1, idx));
      var w = track.clientWidth;
      if (w > 0) {
        try {
          track.scrollTo({
            left: target * w,
            behavior: instant ? "auto" : "smooth",
          });
        } catch (e) {
          track.scrollLeft = target * w;
        }
      }
      syncUI(target);
    }

    track.addEventListener(
      "scroll",
      function () {
        if (rafPending) return;
        rafPending = true;
        window.requestAnimationFrame(function () {
          rafPending = false;
          var w = track.clientWidth;
          if (w <= 0) return;
          var idx = Math.round(track.scrollLeft / w);
          if (idx !== currentIdx && idx >= 0 && idx < total) {
            syncUI(idx);
          }
        });
      },
      { passive: true }
    );

    if (prevBtn) {
      prevBtn.addEventListener("click", function () {
        goToSlide(currentIdx - 1, false);
      });
    }
    if (nextBtn) {
      nextBtn.addEventListener("click", function () {
        goToSlide(currentIdx + 1, false);
      });
    }

    thumbs.forEach(function (thumb, idx) {
      thumb.addEventListener("click", function () {
        goToSlide(idx, false);
      });
    });

    gallery.addEventListener("keydown", function (e) {
      if (e.key === "ArrowLeft") {
        e.preventDefault();
        goToSlide(currentIdx - 1, false);
      } else if (e.key === "ArrowRight") {
        e.preventDefault();
        goToSlide(currentIdx + 1, false);
      }
    });

    window.addEventListener(
      "resize",
      function () {
        goToSlide(currentIdx, true);
      },
      { passive: true }
    );

    syncUI(0);
  }

  function initAll() {
    document.querySelectorAll(".product-gallery--multi").forEach(initProductGallery);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", initAll);
  } else {
    initAll();
  }

  window.LiviGallery = {
    initProductGallery: initProductGallery,
    initAll: initAll,
  };
})();
