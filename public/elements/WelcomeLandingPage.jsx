import React from "react";

const WelcomeLandingPage = () => {
  return (
    <div style={{ width: "100%", padding: "20px", boxSizing: "border-box" }}>
      <div className="wrapper">
        <div className="compact-hero">
          <div className="hero-content">
            <h1 className="hero-title">🚀 Perri The Agent</h1>
            <p className="hero-subtitle">
              The Showcase of new AI Chatbot Agent belong to PPJ Group.
            </p>
          </div>
        </div>
      </div>

      <style>
        {`
        .compact-hero {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            border-radius: 12px;
            margin: 10px 0;
            padding: 20px;
            color: white;
        }
        [data-theme="dark"] .compact-hero {
            background: linear-gradient(135deg, #1e3a8a 0%, #312e81 100%);
        }
        .hero-content {
            text-align: center;
            max-width: 600px;
            margin: 0 auto;
        }
        .hero-title {
            font-size: 1.8rem;
            font-weight: 700;
            margin-bottom: 8px;
            text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.3);
        }
        .hero-subtitle {
            font-size: 1rem;
            margin-bottom: 16px;
            opacity: 0.9;
            text-shadow: 1px 1px 2px rgba(0, 0, 0, 0.2);
        }
        @media (max-width: 768px) {
            .hero-title { font-size: 1.5rem; }
            .hero-subtitle { font-size: 0.9rem; }
        }
        `}
      </style>
    </div>
  );
};

export default WelcomeLandingPage;
