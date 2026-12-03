import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "도시락 레시피",
  description: "도시락 메뉴 구성과 반찬 레시피를 공유하고, 메뉴 이름으로 검색할 수 있다. 회원가입과 로그인으로 나만의 도시락 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
