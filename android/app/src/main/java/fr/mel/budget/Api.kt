package fr.mel.budget

import java.io.ByteArrayOutputStream
import java.io.IOException
import java.net.HttpURLConnection
import java.net.URL
import java.util.UUID
import org.json.JSONArray
import org.json.JSONObject

// Montants en centimes, comme sur le serveur.
data class Categorie(val nom: String, val depense: Long, val plafond: Long, val depassement: Long)

data class Resume(
    val mois: String,
    val aJourAu: String,
    val revenu: Long,
    val depense: Long,
    val reste: Long,
    val parJour: Long?,
    val categories: List<Categorie>,
)

data class Operation(val date: String, val commercant: String, val centimes: Long, val categorie: String)

data class Piste(val nom: String, val nombre: Int, val total: Long)

data class Abonnement(val nom: String, val montant: Long, val hausse: Long)

data class Economies(val pistes: List<Piste>, val abonnements: List<Abonnement>, val frais: Long)

data class Releve(val lues: Int, val ajoutees: Int)

const val TAILLE_MAX = 5 * 1024 * 1024

/** Lecture avec repli sur la copie chiffrée ; l'envoi (avec un corps) exige le serveur. */
private fun appeler(
    adresse: String,
    jeton: String,
    chemin: String,
    corps: ByteArray? = null,
    type: String = "application/json",
): String {
    if (corps != null) return joindre(adresse, jeton, chemin, corps, type)
    return try {
        joindre(adresse, jeton, chemin, null, type).also {
            Cache.garder(chemin, it)
            Cache.horsLigne = null
        }
    } catch (e: IOException) {
        // Seule une panne réseau mène ici : un jeton refusé reste une erreur visible.
        val (reponse, date) = Cache.relire(chemin) ?: throw e
        Cache.horsLigne = date
        reponse
    }
}

/** Appel bloquant : à lancer hors du fil d'affichage. Avec un corps, c'est un POST. */
private fun joindre(
    adresse: String,
    jeton: String,
    chemin: String,
    corps: ByteArray? = null,
    type: String = "application/json",
): String {
    require(adresse.startsWith("https://")) { "l'adresse doit commencer par https://" }
    val connexion = URL("${adresse.trimEnd('/')}$chemin").openConnection() as HttpURLConnection
    try {
        // Déjà hors ligne : inutile de faire attendre à chaque écran.
        connexion.connectTimeout = if (Cache.horsLigne != null) 2_000 else 6_000
        // Le serveur met plus de temps à analyser un PDF.
        connexion.readTimeout = if (corps == null) 10_000 else 60_000
        // Pas de redirection : le jeton ne doit partir que vers l'adresse saisie.
        connexion.instanceFollowRedirects = false
        connexion.setRequestProperty("Authorization", "Bearer $jeton")
        if (corps != null) {
            connexion.requestMethod = "POST"
            connexion.doOutput = true
            connexion.setRequestProperty("Content-Type", type)
            connexion.setFixedLengthStreamingMode(corps.size)
            connexion.outputStream.use { it.write(corps) }
        }
        val code = connexion.responseCode
        if (code == 422) {
            val detail = runCatching {
                JSONObject(connexion.errorStream.bufferedReader().use { it.readText() }).getString("detail")
            }.getOrDefault("demande refusée par le serveur")
            error(detail)
        }
        // Serveur éteint derrière Tailscale (502) : traité comme une panne réseau.
        if (code >= 500) throw IOException("le serveur a répondu $code")
        check(code == 200 || code == 204) { "le serveur a répondu $code" }
        return if (code == 204) "" else connexion.inputStream.bufferedReader().use { it.readText() }
    } finally {
        connexion.disconnect()
    }
}

// Sans mois, le serveur choisit le dernier qui a des opérations.
private fun periode(mois: String?) = mois?.let { "?mois=$it" }.orEmpty()

fun chargerMois(adresse: String, jeton: String): List<String> =
    JSONArray(appeler(adresse, jeton, "/api/mois")).lire { getString(it) }

private fun <T> JSONArray.lire(element: JSONArray.(Int) -> T): List<T> = (0 until length()).map { element(it) }

fun chargerResume(adresse: String, jeton: String, mois: String?): Resume {
    val json = JSONObject(appeler(adresse, jeton, "/api/resume${periode(mois)}"))
    return Resume(
        mois = json.getString("mois"),
        aJourAu = json.getString("a_jour_au"),
        revenu = json.getLong("revenu_reference"),
        depense = json.getLong("depense"),
        reste = json.getLong("reste"),
        parJour = if (json.isNull("par_jour")) null else json.getLong("par_jour"),
        categories = json.getJSONArray("categories").lire { i ->
            val c = getJSONObject(i)
            Categorie(c.getString("nom"), c.getLong("depense"), c.getLong("plafond"), c.getLong("depassement"))
        },
    )
}

fun chargerOperations(adresse: String, jeton: String, mois: String?): List<Operation> =
    JSONArray(appeler(adresse, jeton, "/api/operations${periode(mois)}")).lire { i ->
        val o = getJSONObject(i)
        Operation(o.getString("date"), o.getString("commercant"), o.getLong("centimes"), o.getString("categorie"))
    }

fun chargerCategories(adresse: String, jeton: String): List<String> =
    JSONArray(appeler(adresse, jeton, "/api/categories")).lire { getString(it) }

fun corriger(adresse: String, jeton: String, commercant: String, categorie: String) {
    val corps = JSONObject().put("commercant", commercant).put("categorie", categorie)
    appeler(adresse, jeton, "/api/corrections", corps.toString().toByteArray())
}

fun chargerEconomies(adresse: String, jeton: String, mois: String?): Economies {
    val json = JSONObject(appeler(adresse, jeton, "/api/economies${periode(mois)}"))
    return Economies(
        pistes = json.getJSONArray("pistes").lire { i ->
            val p = getJSONObject(i)
            Piste(p.getString("nom"), p.getInt("nombre"), p.getLong("total"))
        },
        abonnements = json.getJSONArray("abonnements").lire { i ->
            val a = getJSONObject(i)
            Abonnement(a.getString("nom"), a.getLong("montant"), a.getLong("hausse"))
        },
        frais = json.getLong("frais"),
    )
}

fun envoyerReleve(adresse: String, jeton: String, pdf: ByteArray): Releve {
    val limite = "budget-${UUID.randomUUID()}"
    val corps = ByteArrayOutputStream()
    // Nom fixe : le nom d'origine n'a pas à partir, ni à pouvoir casser l'en-tête.
    corps.write(
        ("--$limite\r\nContent-Disposition: form-data; name=\"fichier\"; filename=\"releve.pdf\"\r\n" +
            "Content-Type: application/pdf\r\n\r\n").toByteArray()
    )
    corps.write(pdf)
    corps.write("\r\n--$limite--\r\n".toByteArray())
    val json = JSONObject(
        appeler(adresse, jeton, "/api/releves", corps.toByteArray(), "multipart/form-data; boundary=$limite")
    )
    return Releve(json.getInt("lues"), json.getInt("ajoutees"))
}
