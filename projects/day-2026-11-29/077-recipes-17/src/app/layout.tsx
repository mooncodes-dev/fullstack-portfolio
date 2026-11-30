import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "콩나물 요리 레시피 사이트",
  description: "콩나물로 만드는 반찬과 국을 소개하고, 회원가입과 로그인으로 나만의 콩나물 레시피를 관리할 수 있다. 요리 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
