package fr.mel.budget

import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.setValue
import java.io.File
import java.security.KeyStore
import java.security.MessageDigest
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec

/** Dernières réponses du serveur, chiffrées, pour la lecture hors ligne. */
object Cache {
    private const val CLE = "budget-cache"
    private lateinit var dossier: File

    /** Date des données affichées quand le serveur est injoignable ; null en ligne. */
    var horsLigne by mutableStateOf<Long?>(null)

    fun ouvrir(racine: File) {
        dossier = File(racine, "cache").apply { mkdirs() }
    }

    // La clé reste dans le coffre d'Android : elle ne peut pas en être extraite.
    private fun cle(): SecretKey {
        val coffre = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        (coffre.getKey(CLE, null) as SecretKey?)?.let { return it }
        return KeyGenerator.getInstance(KeyProperties.KEY_ALGORITHM_AES, "AndroidKeyStore").run {
            init(
                KeyGenParameterSpec.Builder(CLE, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                    .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                    .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE)
                    .build()
            )
            generateKey()
        }
    }

    private fun fichier(chemin: String) = File(
        dossier,
        MessageDigest.getInstance("SHA-256").digest(chemin.toByteArray()).joinToString("") { "%02x".format(it) },
    )

    @Synchronized
    fun garder(chemin: String, reponse: String) {
        // Un échec d'écriture ne doit pas empêcher d'afficher la réponse reçue.
        runCatching {
            val chiffre = Cipher.getInstance("AES/GCM/NoPadding").apply { init(Cipher.ENCRYPT_MODE, cle()) }
            fichier(chemin).writeBytes(chiffre.iv + chiffre.doFinal(reponse.toByteArray()))
        }
    }

    /** La réponse gardée et sa date, ou null. */
    @Synchronized
    fun relire(chemin: String): Pair<String, Long>? = runCatching {
        val f = fichier(chemin)
        val contenu = f.readBytes()
        val dechiffre = Cipher.getInstance("AES/GCM/NoPadding").apply {
            init(Cipher.DECRYPT_MODE, cle(), GCMParameterSpec(128, contenu, 0, 12))
        }
        String(dechiffre.doFinal(contenu, 12, contenu.size - 12)) to f.lastModified()
    }.getOrNull()

    @Synchronized
    fun vider() {
        dossier.listFiles()?.forEach { it.delete() }
        horsLigne = null
    }
}

/** Met en réserve tous les mois. Appel bloquant ; s'arrête dès que le serveur manque. */
fun synchroniser(adresse: String, jeton: String) {
    val mois = chargerMois(adresse, jeton)
    for (m in listOf<String?>(null) + mois.reversed()) {
        if (Cache.horsLigne != null) return
        chargerResume(adresse, jeton, m)
        chargerOperations(adresse, jeton, m)
        chargerEconomies(adresse, jeton, m)
    }
    chargerCategories(adresse, jeton)
}
