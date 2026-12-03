import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "그린 스무디 레시피 사이트",
  description: "그린 스무디 레시피와 채소 과일 조합을 공유하고, 스무디 이름으로 레시피를 검색할 수 있다. 회원가입과 로그인으로 나만의 레시피를 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
