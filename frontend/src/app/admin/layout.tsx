import Portal from '@/components/Portal';

export default function Layout({ children }: { children: React.ReactNode }) {
  return <Portal role="ADMINISTRATOR">{children}</Portal>;
}
