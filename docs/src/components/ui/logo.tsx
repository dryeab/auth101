import LogoDarkClosed from "@/assets/logo/logo-dark-closed.svg";
import LogoDark from "@/assets/logo/logo-dark.svg";
import LogoLightClosed from "@/assets/logo/logo-light-closed.svg";
import LogoLight from "@/assets/logo/logo-light.svg";
import { cn } from "@/lib/utils";
import { useTheme } from "../theme-provider";

function Logo({
  className,
  closed = true,
  ...props
}: React.ComponentProps<"img"> & { closed?: boolean }) {
  const { theme } = useTheme();
  return (
    <div className={cn("", className)} {...props}>
      <img
        src={
          theme === "light"
            ? closed
              ? LogoLightClosed
              : LogoLight
            : closed
              ? LogoDarkClosed
              : LogoDark
        }
        alt="Logo"
        className="w-full h-full"
      />
    </div>
  );
}

export default Logo;
