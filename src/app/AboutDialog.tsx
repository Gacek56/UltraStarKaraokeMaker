import { useEffect, useState } from "react";
import { openUrl } from "@tauri-apps/plugin-opener";
import { useI18n } from "../i18n";
import { APP_SHORT_NAME, BASE_VERSION } from "./appName";
import { LINKS } from "./links";
import LogoMark from "./LogoMark";

// Página "Sobre" (overlay): versão, links do projeto e formas de apoio.
export default function AboutDialog({
  appVersion,
  pixCopied,
  onCopyPix,
  onClose,
}: {
  appVersion: string;
  pixCopied: boolean;
  onCopyPix: () => void;
  onClose: () => void;
}) {
  const { t } = useI18n();
  const [failedUrl, setFailedUrl] = useState<string | null>(null);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  // The app window does not follow web links by itself: the opener plugin
  // hands them to the default browser.
  const link = (id: keyof typeof LINKS, label: string) => (
    <a
      href={LINKS[id]}
      title={LINKS[id]}
      onClick={(e) => {
        e.preventDefault();
        setFailedUrl(null);
        openUrl(LINKS[id]).catch(() => setFailedUrl(LINKS[id]));
      }}
    >
      {label}
    </a>
  );

  return (
    <div className="about-overlay" onClick={onClose}>
      <div
        className="about-box"
        role="dialog"
        aria-modal="true"
        aria-label={t("aboutTitle")}
        onClick={(e) => e.stopPropagation()}
      >
        <LogoMark size={56} />
        <h2>{t("aboutTitle", { name: APP_SHORT_NAME })}</h2>
        <p className="about-version">
          based on {BASE_VERSION}
          {appVersion && <br />}
          {appVersion && t("aboutVersion", { v: appVersion })}
        </p>
        <p className="about-tagline">{t("aboutTagline")}</p>

        <section className="about-section">
          <h3>{t("aboutModTitle")}</h3>
          <p>{t("aboutModNote", { base: BASE_VERSION })}</p>
          <p>{link("modRepo", t("aboutModRepo"))}</p>
          <p>{t("aboutLicense")} {link("weights", "CC-BY-NC 4.0")}</p>
        </section>

        <section className="about-section">
          <h3>{t("aboutOrigTitle")}</h3>
          <p>{t("aboutMadeWith")}</p>
          <p>
            {link("repo", t("aboutOrigRepo"))}
            {" · "}
            {link("instagram", "@prof.walterfr")}
          </p>
          <p>{t("aboutSupport")}</p>
          <p>
            {link("sponsors", "GitHub Sponsors")}
            {" · "}
            {link("kofi", "Ko-fi")}
            {" · "}
            {link("coffee", "Buy Me a Coffee")}
          </p>
          <button className="mini-button" onClick={onCopyPix}>
            {pixCopied ? t("aboutPixCopied") : t("aboutPixCopy")}
          </button>
        </section>

        {failedUrl && (
          <p className="about-link-failed" role="alert">
            {t("linkFailed", { url: failedUrl })}
          </p>
        )}
        <button className="secondary" onClick={onClose}>
          {t("aboutClose")}
        </button>
      </div>
    </div>
  );
}
