import { useEffect, useState } from "react";
import type { FormEvent } from "react";
import {
  FaArrowRightToBracket, FaBoxesStacked, FaCartShopping, FaEye, FaEyeSlash, FaFileLines, FaUserPlus,
} from "react-icons/fa6";
import { TahiryMark } from "../components/TahiryMark";
import { ApiError, loadAuthOptions, login, register } from "../services/api";
import type { Account } from "../services/api";

const features = [
  {
    id: "inventory", title: "Inventaire", icon: FaBoxesStacked,
    description: "Consultez les quantités disponibles, les commandes en cours et les seuils d’alerte.",
  },
  {
    id: "policies", title: "Procédures", icon: FaFileLines,
    description: "Vérifiez la procédure applicable à votre achat et ouvrez directement l’article cité.",
  },
  {
    id: "purchase", title: "Réapprovisionnement", icon: FaCartShopping,
    description: "Estimez la quantité à commander et le montant en ariary, puis comparez-le à votre budget.",
  },
] as const;

export function LoginPage({ onLogin, sessionNotice }: { onLogin: (account: Account) => void; sessionNotice: string }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [confirmation, setConfirmation] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [pending, setPending] = useState(false);
  const [error, setError] = useState("");
  const [invalidField, setInvalidField] = useState("");
  const [registrationEnabled, setRegistrationEnabled] = useState(false);
  const [creating, setCreating] = useState(false);
  const [activeFeature, setActiveFeature] = useState<(typeof features)[number]>(features[0]);

  useEffect(() => {
    const controller = new AbortController();
    loadAuthOptions(controller.signal)
      .then((options) => setRegistrationEnabled(options.registration_enabled))
      .catch(() => {});
    return () => controller.abort();
  }, []);

  function changeMode() {
    setCreating(!creating);
    setError("");
    setInvalidField("");
    setPassword("");
    setConfirmation("");
    setShowPassword(false);
  }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (pending || !username.trim() || !password) return;
    const form = event.currentTarget;
    function showFieldError(field: string, message: string) {
      setInvalidField(field);
      setError(message);
      const input = form.elements.namedItem(field);
      if (input instanceof HTMLInputElement) input.focus();
    }
    if (creating && password !== confirmation) {
      showFieldError("confirmation", "Les deux mots de passe doivent être identiques.");
      return;
    }
    setPending(true);
    setError("");
    setInvalidField("");
    try {
      const authenticate = creating ? register : login;
      onLogin(await authenticate(username.trim(), password));
    } catch (cause) {
      const message = cause instanceof Error ? cause.message : "L’opération a échoué.";
      if (cause instanceof ApiError && cause.field) showFieldError(cause.field, message);
      else setError(message);
    } finally {
      setPending(false);
    }
  }

  return (
    <main className="login-shell">
      <aside className="login-intro" aria-label="Présentation de Tahiry AI">
        <div className="brand">
          <span className="brand-icon"><TahiryMark /></span>
          <span><strong>Tahiry AI</strong><small>MadaTech Distribution</small></span>
        </div>
        <div className="login-story">
          <p className="login-story-title">Du stock disponible<br /><em>à la décision d’achat.</em></p>
          <ul aria-label="Fonctions de Tahiry AI">
            {features.map((feature) => (
              <li key={feature.id}>
                <button type="button" aria-pressed={activeFeature.id === feature.id} aria-controls="login-feature"
                  onClick={() => setActiveFeature(feature)}>
                  <feature.icon aria-hidden="true" />{feature.title}
                </button>
              </li>
            ))}
          </ul>
          <p className="login-feature" id="login-feature" role="status">{activeFeature.description}</p>
        </div>
        <footer className="login-intro-footer">
          Identifiez les produits à réapprovisionner, estimez le coût et vérifiez la règle d’achat applicable.
        </footer>
      </aside>
      <section className="login-main" aria-labelledby="login-title">
        <div className="login-form-wrap">
          <header className="login-heading">
            <span className="login-mark"><TahiryMark /></span>
            <h1 id="login-title">{creating ? "Créer un compte" : "Connexion à Tahiry AI"}</h1>
            <p className="muted">{creating ? "Créez votre accès à l’espace de démonstration." : "Consultez votre inventaire et préparez vos achats."}</p>
          </header>
          {sessionNotice && !creating && <p className="notice login-notice" role="status">{sessionNotice}</p>}
          {error && <p className="notice error" id="login-error" role="alert">{error}</p>}
          <form className="login-form" onSubmit={submit}>
            <div className="login-field">
              <label htmlFor="login-username">Identifiant ou adresse e-mail</label>
              <input id="login-username" name="username" autoComplete="username" autoCapitalize="none"
                spellCheck={false} maxLength={120} required value={username}
                placeholder={creating ? "Ex. achats@exemple.fr" : "Votre identifiant ou e-mail"}
                aria-invalid={invalidField === "username"}
                aria-describedby={invalidField === "username" ? "login-error" : creating ? "username-help" : undefined}
                onChange={(event) => setUsername(event.target.value)} />
              {creating && <small id="username-help">Utilisez un e-mail ou un identifiant sans espace, par exemple stock.mada.</small>}
            </div>
            <div className="login-field">
              <label htmlFor="login-password">Mot de passe</label>
              <div className="password-field">
                <input id="login-password" name="password" type={showPassword ? "text" : "password"}
                  autoComplete={creating ? "new-password" : "current-password"} maxLength={256}
                  minLength={creating ? 12 : undefined} required value={password}
                  aria-invalid={invalidField === "password"}
                  aria-describedby={invalidField === "password" ? "login-error" : creating ? "password-help" : undefined}
                  placeholder={creating ? "Nouveau mot de passe" : "Votre mot de passe"}
                  onChange={(event) => setPassword(event.target.value)} />
                <button type="button" aria-controls="login-password" onClick={() => setShowPassword(!showPassword)}>
                  {showPassword ? <FaEyeSlash aria-hidden="true" /> : <FaEye aria-hidden="true" />}
                  {showPassword ? "Masquer" : "Afficher"}
                </button>
              </div>
              {creating && <small id="password-help">12 caractères minimum.</small>}
            </div>
            {creating && <div className="login-field">
              <label htmlFor="login-confirmation">Confirmer le mot de passe</label>
              <input id="login-confirmation" name="confirmation" type={showPassword ? "text" : "password"}
                autoComplete="new-password" maxLength={256} required value={confirmation}
                aria-invalid={invalidField === "confirmation"}
                aria-describedby={invalidField === "confirmation" ? "login-error" : undefined}
                onChange={(event) => setConfirmation(event.target.value)} />
            </div>}
            <button className="primary-button" type="submit" disabled={pending}>
              {creating ? <FaUserPlus aria-hidden="true" /> : <FaArrowRightToBracket aria-hidden="true" />}
              {pending ? (creating ? "Création en cours…" : "Connexion en cours…") : (creating ? "Créer mon compte" : "Se connecter")}
            </button>
          </form>
          {registrationEnabled && <div className="login-switch">
            <span>{creating ? "Vous avez déjà un compte ?" : "Première visite ?"}</span>
            <button type="button" onClick={changeMode} disabled={pending}>
              {creating ? <FaArrowRightToBracket aria-hidden="true" /> : <FaUserPlus aria-hidden="true" />}
              {creating ? "Se connecter" : "Créer un compte"}
            </button>
          </div>}
        </div>
      </section>
    </main>
  );
}
