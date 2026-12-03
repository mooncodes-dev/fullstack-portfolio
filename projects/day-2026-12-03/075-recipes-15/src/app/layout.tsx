import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "홈카페 디저트 레시피 사이트",
  description: "홈카페 디저트 레시피를 공유하고, 디저트 이름으로 레시피를 검색할 수 있다. 회원가입과 로그인으로 나만의 음료 기록을 관리할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
