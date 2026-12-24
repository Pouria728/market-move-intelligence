import React from "react";

// On every page: what the site is not (financial advice), and where to read
// about privacy, data sources and the method.
export default function SiteFooter({ onOpenAbout, onOpenMethod }) {
  return (
    <footer className="site-footer">
      <p className="site-footer__notice">
        <strong>Not financial advice.</strong> This site explains and measures how news moved prices - for
        information and learning only. It never says what to buy or sell. Prices can be delayed, and AI-written text
        can be wrong: check the linked headline before relying on it.
      </p>
      <nav className="site-footer__links" aria-label="About this site">
        <button type="button" onClick={() => onOpenAbout("privacy")}>
          Privacy
        </button>
        <button type="button" onClick={() => onOpenAbout("sources")}>
          Data sources
        </button>
        <button type="button" onClick={onOpenMethod}>
          How we measure
        </button>
        <a href="https://github.com/Pouria728/market-move-intelligence" target="_blank" rel="noopener noreferrer">
          Source code
        </a>
      </nav>
    </footer>
  );
}
