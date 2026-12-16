package fr.mel.budget

import android.content.ContentResolver
import android.net.Uri
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.ByteArrayOutputStream
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

enum class Onglet(val titre: String, val icone: Int) {
    ACCUEIL("Accueil", R.drawable.accueil),
    OPERATIONS("Opérations", R.drawable.operations),
    ECONOMIES("Économies", R.drawable.economies),
    AJOUTER("Ajouter", R.drawable.ajouter),
}

/** Ce qui survit au verrouillage et à la rotation. Rien n'est écrit sur le disque. */
class EtatApp : ViewModel() {
    var deverrouille by mutableStateOf(false)
    var onglet by mutableStateOf(Onglet.ACCUEIL)
    /** Mois affiché, commun aux écrans ; null pour le dernier. */
    var mois by mutableStateOf<String?>(null)

    /** PDF choisi ou partagé, pas encore envoyé. */
    var attente by mutableStateOf<Uri?>(null)
        private set
    var aConfirmer by mutableStateOf(false)
        private set
    var envoiEnCours by mutableStateOf(false)
        private set
    var message by mutableStateOf<Result<String>?>(null)
        private set

    fun proposer(uri: Uri, confirmation: Boolean) {
        onglet = Onglet.AJOUTER
        // Un Uri file:// pourrait désigner un fichier privé de l'application.
        if (uri.scheme != ContentResolver.SCHEME_CONTENT) return refuser("Ce fichier ne peut pas être accepté.")
        message = null
        aConfirmer = confirmation
        attente = uri
    }

    fun refuser(raison: String) {
        onglet = Onglet.AJOUTER
        message = Result.failure(IllegalArgumentException(raison))
    }

    fun confirmer() {
        aConfirmer = false
    }

    fun annuler() {
        attente = null
        aConfirmer = false
    }

    /** À n'appeler que depuis un écran déverrouillé. */
    fun envoyer(fichiers: ContentResolver, adresse: String, jeton: String) {
        val uri = attente ?: return
        if (aConfirmer || envoiEnCours) return
        attente = null
        envoiEnCours = true
        message = null
        viewModelScope.launch {
            message = withContext(Dispatchers.IO) {
                runCatching {
                    val r = envoyerReleve(adresse, jeton, lire(fichiers, uri))
                    "${r.lues} opérations lues, ${r.ajoutees} ajoutées."
                }
            }
            envoiEnCours = false
        }
    }

    // La taille annoncée par le fournisseur n'est pas fiable : on compte en lisant.
    private fun lire(fichiers: ContentResolver, uri: Uri): ByteArray {
        val flux = checkNotNull(fichiers.openInputStream(uri)) { "fichier illisible" }
        return flux.use { entree ->
            val contenu = ByteArrayOutputStream()
            val tampon = ByteArray(64 * 1024)
            while (true) {
                val n = entree.read(tampon)
                if (n < 0) break
                contenu.write(tampon, 0, n)
                check(contenu.size() <= TAILLE_MAX) { "le fichier dépasse 5 Mo" }
            }
            contenu.toByteArray()
        }
    }
}
