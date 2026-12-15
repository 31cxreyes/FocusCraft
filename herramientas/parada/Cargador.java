import com.sun.tools.attach.VirtualMachine;

/**
 * Mete el agente en una JVM que ya esta corriendo.
 *
 *   java -cp . Cargador <pid> agente.jar
 *
 * Solo sirve para servidores que se prendieron sin consola y sin tubo de
 * entrada: los que arranco el panel se apagan con stop por stdin.
 */
public final class Cargador {

    public static void main(String[] args) throws Exception {
        if (args.length < 2) {
            System.err.println("uso: Cargador <pid> <agente.jar>");
            System.exit(2);
        }
        VirtualMachine vm = VirtualMachine.attach(args[0]);
        try {
            vm.loadAgent(args[1]);
            System.out.println("[parada] agente entregado al pid " + args[0]);
        } finally {
            vm.detach();
        }
    }
}
