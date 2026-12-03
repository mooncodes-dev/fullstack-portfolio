import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "세계 축제 음식 레시피 사이트",
  description: "여러 나라의 축제 음식 레시피를 한곳에 모으고, 나라 이름으로 레시피를 검색할 수 있다. 관리자가 레시피를 검수하고 회원을 관리할 수 있다. 회원가입과 로그인으로 회원을 구분한다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
