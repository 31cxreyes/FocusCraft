import java.lang.instrument.Instrumentation;

/**
 * Agente que solo sabe una cosa: pedirle a la JVM que se apague bien.
 *
 * System.exit dispara los shutdown hooks, y el servidor dedicado tiene uno que
 * llama a stopServer(). Ese es el camino que guarda el mundo. Matar el proceso
 * con taskkill no pasa por ahi y deja los chunks sin escribir.
 */
public final class Agente {

    public static void agentmain(String argumentos, Instrumentation inst) {
        System.out.println("[parada] agente cargado; pidiendo apagado ordenado");
        Thread hilo = new Thread(() -> {
            try {
                Thread.sleep(500L);
            } catch (InterruptedException cortado) {
                Thread.currentThread().interrupt();
            }
            System.exit(0);
        }, "apagado-ordenado");
        hilo.setDaemon(false);
        hilo.start();
    }
}
