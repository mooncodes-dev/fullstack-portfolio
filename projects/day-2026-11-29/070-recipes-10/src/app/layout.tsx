import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "옥수수 요리 레시피 사이트",
  description: "옥수수로 만드는 요리를 소개하고, 회원가입과 로그인으로 나만의 옥수수 레시피를 관리할 수 있다. 요리 이름으로 검색할 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
