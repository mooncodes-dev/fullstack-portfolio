import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "폭염 주의 기록 페이지",
  description: "폭염일과 온열질환 예방법을 기록하고, 회원가입과 로그인으로 나만의 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
