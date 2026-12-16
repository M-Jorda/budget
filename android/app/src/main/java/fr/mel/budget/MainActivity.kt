package fr.mel.budget

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.view.WindowManager
import androidx.activity.compose.setContent
import androidx.activity.result.contract.ActivityResultContracts
import androidx.activity.viewModels
import androidx.biometric.BiometricManager.Authenticators.BIOMETRIC_STRONG
import androidx.biometric.BiometricManager.Authenticators.DEVICE_CREDENTIAL
import androidx.biometric.BiometricPrompt
import androidx.core.content.ContextCompat
import androidx.core.content.IntentCompat
import androidx.fragment.app.FragmentActivity

class MainActivity : FragmentActivity() {
    private val etat: EtatApp by viewModels()

    // Déclaré ici : le résultat arrive alors que l'écran verrouillé a remplacé les autres.
    private val choisirPdf = registerForActivityResult(ActivityResultContracts.OpenDocument()) { uri ->
        if (uri != null) etat.proposer(uri, confirmation = false)
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        window.addFlags(WindowManager.LayoutParams.FLAG_SECURE)
        Cache.ouvrir(filesDir)
        val reglages = getSharedPreferences("connexion", MODE_PRIVATE)
        setContent {
            Theme {
                if (etat.deverrouille) {
                    Application(reglages, etat) { choisirPdf.launch(arrayOf("application/pdf")) }
                } else {
                    EcranVerrouille(::demanderEmpreinte)
                }
            }
        }
        if (savedInstanceState == null) {
            recevoir(intent)
            if (!etat.deverrouille) demanderEmpreinte()
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        recevoir(intent)
    }

    private fun recevoir(intent: Intent) {
        if (intent.action != Intent.ACTION_SEND) return
        // Rouvrir depuis les applications récentes redonne l'ancien partage.
        if (intent.flags and Intent.FLAG_ACTIVITY_LAUNCHED_FROM_HISTORY != 0) return
        val uri = IntentCompat.getParcelableExtra(intent, Intent.EXTRA_STREAM, Uri::class.java)
        if (intent.type == "application/pdf" && uri != null) {
            etat.proposer(uri, confirmation = true)
        } else {
            etat.refuser("Seul un fichier PDF peut être reçu.")
        }
    }

    override fun onStop() {
        super.onStop()
        if (!isChangingConfigurations) etat.deverrouille = false
    }

    private fun demanderEmpreinte() {
        val retour = object : BiometricPrompt.AuthenticationCallback() {
            override fun onAuthenticationSucceeded(result: BiometricPrompt.AuthenticationResult) {
                etat.deverrouille = true
            }
        }
        BiometricPrompt(this, ContextCompat.getMainExecutor(this), retour).authenticate(
            BiometricPrompt.PromptInfo.Builder()
                .setTitle("Ouvrir Budget")
                .setAllowedAuthenticators(BIOMETRIC_STRONG or DEVICE_CREDENTIAL)
                .build()
        )
    }
}
