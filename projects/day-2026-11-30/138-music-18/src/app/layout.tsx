import type { Metadata } from 'next';
import './globals.css';

export const metadata: Metadata = {
  title: "재즈 공연 후기 사이트",
  description: "재즈 공연 후기와 연주자 정보를 공유하고, 공연장 사진을 파일로 업로드할 수 있다. 방문자가 후기에 좋아요를 누를 수 있다.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="ko">
      <body className="min-h-screen bg-zinc-950 text-zinc-100 antialiased">{children}</body>
    </html>
  );
}
