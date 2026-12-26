import { useEffect, useState } from "react";
import { invoke } from "@tauri-apps/api/core";
import { writeText } from "@tauri-apps/plugin-clipboard-manager";
import { useI18n } from "../i18n";

// Folded instructions to run the AI setup script by hand, with the real path
// of this installation.
export default function ManualSetup() {
  const { t, lang } = useI18n();
  const [command, setCommand] = useState("");
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    invoke<string>("manual_setup_command", { lang }).then(setCommand).catch(() => setCommand(""));
  }, [lang]);

  async function copy() {
    try {
      await writeText(command);
      setCopied(true);
      setTimeout(() => setCopied(false), 2500);
    } catch {
      /* clipboard unavailable: the text can still be selected */
    }
  }

  if (!command) return null;
  return (
    <details className="manual-setup">
      <summary>{t("manualSetupOpen")}</summary>
      <ol>
        <li>
          {t("manualSetupCopy")}
          <div className="manual-setup-command">
            <code>{command}</code>
            <button className="mini-button" onClick={() => void copy()}>
              {copied ? t("manualSetupCopied") : t("manualSetupCopyBtn")}
            </button>
          </div>
        </li>
        <li>{t("manualSetupClose")}</li>
        <li>{t("manualSetupOpenPs")}</li>
        <li>{t("manualSetupPaste")}</li>
        <li>{t("manualSetupWait")}</li>
      </ol>
      <p className="field-hint">{t("manualSetupLog")}</p>
    </details>
  );
}
